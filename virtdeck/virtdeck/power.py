"""Graceful reboot/shutdown that actually reports what happened.

libvirt's reboot()/shutdown() only *ask* the guest (via the QEMU guest agent or an
ACPI power-button press). A guest that doesn't handle ACPI — minimal Alpine/Void
installs without acpid, installers, live ISOs — silently ignores the request, and
libvirt's pending "fake reboot" flag stays set (so a later in-guest poweroff would
reboot instead). This module drives the request and watches libvirt events:

  reboot:   guest agent → ACPI → Ctrl+Alt+Del (non-Windows) → [force reset | ask]
  shutdown: guest agent → ACPI → [force off | ask]

"ask" (the default) leaves the VM alone and shows "the guest didn't respond" with a
Force button in the UI; per-VM settings can opt in to forcing automatically.
"""
from __future__ import annotations

import threading
import time
import xml.etree.ElementTree as ET

import libvirt

NS = "https://virtdeck.dev/xmlns/settings/1.0"
DEFAULTS = {"os": "", "power_timeout": 90, "power_fallback": "ask", "cad": True, "auto_eject": False}
KEEP_DONE = 25           # seconds a finished request stays visible
KEEP_STUCK = 15 * 60     # how long an unanswered request is remembered
CAD_AFTER = 20           # seconds to wait for ACPI before trying Ctrl+Alt+Del
# Linux keycodes: KEY_LEFTCTRL, KEY_LEFTALT, KEY_DELETE
CAD_KEYS = [29, 56, 111]


def read_settings(d: libvirt.virDomain) -> dict:
    s = dict(DEFAULTS)
    try:
        el = ET.fromstring(d.metadata(libvirt.VIR_DOMAIN_METADATA_ELEMENT, NS, libvirt.VIR_DOMAIN_AFFECT_CONFIG))
    except (libvirt.libvirtError, ET.ParseError):
        el = None
    if el is not None:
        s["os"] = el.get("os", "")
        try:
            s["power_timeout"] = max(15, min(int(el.get("power_timeout", 90)), 3600))
        except ValueError:
            pass
        if el.get("power_fallback") in ("ask", "force"):
            s["power_fallback"] = el.get("power_fallback")
        s["cad"] = el.get("cad", "1") == "1"
        s["auto_eject"] = el.get("auto_eject", "0") == "1"
    if not s["os"]:
        try:
            x = d.XMLDesc(libvirt.VIR_DOMAIN_XML_INACTIVE)
            s["os"] = "windows" if "<hyperv" in x else "linux"
        except libvirt.libvirtError:
            s["os"] = "linux"
    return s


def write_settings(d: libvirt.virDomain, s: dict) -> None:
    xml = (f"<settings os='{s.get('os') or ''}' power_timeout='{int(s['power_timeout'])}' "
           f"power_fallback='{s['power_fallback']}' cad='{1 if s.get('cad', True) else 0}' "
           f"auto_eject='{1 if s.get('auto_eject') else 0}'/>")
    flags = libvirt.VIR_DOMAIN_AFFECT_CONFIG
    if d.isActive():
        flags |= libvirt.VIR_DOMAIN_AFFECT_LIVE
    d.setMetadata(libvirt.VIR_DOMAIN_METADATA_ELEMENT, xml, "virtdeck", NS, flags)


class PowerOps:
    def __init__(self, virt):
        self.virt = virt
        self.ops: dict[str, dict] = {}
        self.lock = threading.RLock()
        self.events_ok = False
        threading.Thread(target=self._ticker, daemon=True, name="power-ops").start()

    # ------------------------------------------------------------ public API
    def request(self, d: libvirt.virDomain, action: str) -> dict:
        state = d.state()[0]
        if state not in (libvirt.VIR_DOMAIN_RUNNING, libvirt.VIR_DOMAIN_BLOCKED):
            raise ValueError("the machine must be running" if action == "reboot" else "the machine is not running")
        s = read_settings(d)
        uuid = d.UUIDString()
        now = time.time()
        op = {
            "action": action, "status": "requested", "method": None, "started": now,
            "deadline": now + s["power_timeout"], "fallback": s["power_fallback"],
            "cad_at": now + min(CAD_AFTER, s["power_timeout"] / 2) if (
                action == "reboot" and s["cad"] and s["os"] != "windows") else None,
            "cad_sent": False, "acknowledged": False, "error": None, "finished": None,
            "os": s["os"], "events": self.events_ok,
        }
        with self.lock:
            self.ops[uuid] = op
        t = threading.Thread(target=self._initiate, args=(d, op), daemon=True)
        t.start()
        t.join(3)  # usually instant; a hung guest agent must not block the HTTP request
        if op["status"] == "error":
            raise ValueError(op["error"] or "request failed")
        return self.public(op)

    def get(self, uuid: str) -> dict | None:
        with self.lock:
            op = self.ops.get(uuid)
            return self.public(op) if op else None

    def force(self, d: libvirt.virDomain) -> None:
        uuid = d.UUIDString()
        with self.lock:
            op = self.ops.get(uuid)
        action = op["action"] if op else "reboot"
        if action == "reboot":
            d.reset()  # also clears libvirt's stale fake-reboot flag
        else:
            d.destroy()
        if op:
            self._finish(op, "forced")

    def dismiss(self, uuid: str) -> None:
        with self.lock:
            self.ops.pop(uuid, None)

    @staticmethod
    def public(op: dict) -> dict:
        now = time.time()
        return {
            "action": op["action"], "status": op["status"], "method": op["method"],
            "acknowledged": op["acknowledged"], "error": op["error"], "fallback": op["fallback"],
            "elapsed": int(now - op["started"]),
            "remaining": max(0, int(op["deadline"] - now)) if op["status"] == "requested" else 0,
            "cad_sent": op["cad_sent"], "events": op["events"],
        }

    # ---------------------------------------------------------- libvirt events
    def on_reboot(self, uuid: str) -> None:
        with self.lock:
            op = self.ops.get(uuid)
            if op and op["action"] == "reboot" and op["status"] in ("requested", "unresponsive"):
                self._finish(op, "done")

    def on_lifecycle(self, uuid: str, event: int, detail: int) -> None:
        with self.lock:
            op = self.ops.get(uuid)
            if not op or op["status"] not in ("requested", "unresponsive"):
                return
            if event == libvirt.VIR_DOMAIN_EVENT_STOPPED:
                self._finish(op, "done" if op["action"] == "shutdown" else "stopped")

    # --------------------------------------------------------------- internals
    def _finish(self, op: dict, status: str) -> None:
        with self.lock:
            op["status"] = status
            op["finished"] = time.time()

    def _initiate(self, d: libvirt.virDomain, op: dict) -> None:
        reboot = op["action"] == "reboot"
        # 1. QEMU guest agent: if it accepts, the guest has definitely acknowledged the request.
        try:
            if reboot:
                d.reboot(libvirt.VIR_DOMAIN_REBOOT_GUEST_AGENT)
            else:
                d.shutdownFlags(libvirt.VIR_DOMAIN_SHUTDOWN_GUEST_AGENT)
            op["method"], op["acknowledged"] = "guest agent", True
            return
        except libvirt.libvirtError:
            pass
        # 2. ACPI power button.
        try:
            if reboot:
                d.reboot(libvirt.VIR_DOMAIN_REBOOT_ACPI_POWER_BTN)
            else:
                d.shutdownFlags(libvirt.VIR_DOMAIN_SHUTDOWN_ACPI_POWER_BTN)
            op["method"] = "ACPI"
        except libvirt.libvirtError as e:
            # Some hypervisors/drivers don't take flags; plain request as a last resort.
            try:
                if reboot:
                    d.reboot(0)
                else:
                    d.shutdown()
                op["method"] = "default"
            except libvirt.libvirtError:
                op["error"] = str(e)
                self._finish(op, "error")

    def _ticker(self) -> None:
        while True:
            time.sleep(1)
            try:
                self._tick()
            except Exception:  # noqa: BLE001 — never let the ticker die
                pass

    def _tick(self) -> None:
        now = time.time()
        with self.lock:
            items = list(self.ops.items())
        for uuid, op in items:
            st = op["status"]
            if st not in ("requested", "unresponsive"):
                if op["finished"] and now - op["finished"] > KEEP_DONE:
                    with self.lock:
                        self.ops.pop(uuid, None)
                continue
            if now - op["started"] > KEEP_STUCK:
                with self.lock:
                    self.ops.pop(uuid, None)
                continue
            try:
                d = self.virt.conn.lookupByUUIDString(uuid)
            except Exception:  # noqa: BLE001
                self._finish(op, "stopped")
                continue
            # Shutdown completion doesn't need events: just look.
            if not d.isActive():
                self._finish(op, "done" if op["action"] == "shutdown" else "stopped")
                continue
            if st != "requested":
                continue
            if op["cad_at"] and not op["cad_sent"] and not op["acknowledged"] and now >= op["cad_at"]:
                try:
                    d.sendKey(libvirt.VIR_KEYCODE_SET_LINUX, 0, CAD_KEYS, len(CAD_KEYS), 0)
                    op["cad_sent"] = True
                    op["method"] = f"{op['method'] or 'ACPI'} + Ctrl+Alt+Del"
                except libvirt.libvirtError:
                    op["cad_at"] = None
            if now >= op["deadline"]:
                if op["fallback"] == "force" and not op["acknowledged"]:
                    try:
                        self.force(d)
                    except libvirt.libvirtError as e:
                        op["error"] = str(e)
                        self._finish(op, "error")
                elif op["action"] == "reboot" and not op["events"]:
                    self._finish(op, "unknown")  # can't observe reboots without events
                else:
                    with self.lock:
                        op["status"] = "unresponsive"
