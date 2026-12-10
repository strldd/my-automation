"""Thin, thread-safe wrapper around libvirt used by the VirtDeck web API."""
from __future__ import annotations

import logging
import os
import re
import threading
import time
import uuid as uuidlib
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import libvirt

from . import nics, power, usb
from .common import VirtError, resolve_scope

log = logging.getLogger("virtdeck")

# Silence libvirt's default stderr error handler; we surface errors via the API.
libvirt.registerErrorHandler(lambda *_: None, None)

_EVENTS_READY = False


def _start_event_loop() -> bool:
    """libvirt events (reboot/lifecycle) need an event loop registered before connecting."""
    global _EVENTS_READY
    if _EVENTS_READY:
        return True
    try:
        libvirt.virEventRegisterDefaultImpl()
    except Exception:  # noqa: BLE001
        return False

    def loop():
        while True:
            try:
                libvirt.virEventRunDefaultImpl()
            except Exception:  # noqa: BLE001
                time.sleep(1)
    threading.Thread(target=loop, daemon=True, name="libvirt-events").start()
    _EVENTS_READY = True
    return True

STATE_NAMES = {
    libvirt.VIR_DOMAIN_NOSTATE: "unknown",
    libvirt.VIR_DOMAIN_RUNNING: "running",
    libvirt.VIR_DOMAIN_BLOCKED: "running",
    libvirt.VIR_DOMAIN_PAUSED: "paused",
    libvirt.VIR_DOMAIN_SHUTDOWN: "shutting-down",
    libvirt.VIR_DOMAIN_SHUTOFF: "shutoff",
    libvirt.VIR_DOMAIN_CRASHED: "crashed",
    libvirt.VIR_DOMAIN_PMSUSPENDED: "suspended",
}


class Virt:
    def __init__(self, uri: str):
        self.uri = uri
        self._conn: libvirt.virConnect | None = None
        self._lock = threading.Lock()
        self._cpu_samples: dict[str, tuple[float, int]] = {}
        self._host_cpu_sample: tuple[int, int] | None = None
        self.jobs: dict[str, dict] = {}
        self.events = _start_event_loop()
        self.power = power.PowerOps(self)
        self.usb = usb.UsbOps(self)
        self.nics = nics.NicOps(self)
        self.pool_errors: dict[str, str] = {}
        self._started: dict[str, float] = {}  # uuid → when we saw the guest start (for auto-eject)

    # ------------------------------------------------------------------ conn
    @property
    def conn(self) -> libvirt.virConnect:
        with self._lock:
            if self._conn is not None:
                try:
                    if self._conn.isAlive():
                        return self._conn
                except libvirt.libvirtError:
                    pass
            try:
                self._conn = libvirt.open(self.uri)
            except libvirt.libvirtError as e:
                raise VirtError(f"Cannot connect to {self.uri}: {e}") from e
            self._subscribe(self._conn)
            return self._conn

    def _subscribe(self, c: libvirt.virConnect) -> None:
        ok = False
        if self.events:
            try:
                c.setKeepAlive(10, 3)
            except libvirt.libvirtError:
                pass
            try:
                c.domainEventRegisterAny(None, libvirt.VIR_DOMAIN_EVENT_ID_REBOOT,
                                         lambda _c, d, _o: self._on_reboot_event(d), None)
                c.domainEventRegisterAny(None, libvirt.VIR_DOMAIN_EVENT_ID_LIFECYCLE,
                                         lambda _c, d, ev, det, _o: self._on_lifecycle_event(d, ev, det), None)
                ok = True
            except libvirt.libvirtError:
                ok = False
        self.power.events_ok = ok

    # ------------------------------------------------- guest events / auto-eject
    AUTO_EJECT_GRACE = 15  # seconds a guest must have been up before a "reboot" counts

    def _on_reboot_event(self, d: libvirt.virDomain) -> None:
        uuid = d.UUIDString()
        self.power.on_reboot(uuid)
        self._auto_eject_async(uuid, "reboot")

    def _on_lifecycle_event(self, d: libvirt.virDomain, event: int, detail: int) -> None:
        uuid = d.UUIDString()
        self.power.on_lifecycle(uuid, event, detail)
        if event == libvirt.VIR_DOMAIN_EVENT_STARTED:
            self._started[uuid] = time.time()
        elif event == libvirt.VIR_DOMAIN_EVENT_STOPPED:
            self._started.pop(uuid, None)
            self._auto_eject_async(uuid, "stopped")

    def _auto_eject_async(self, uuid: str, why: str) -> None:
        # Event callbacks run on libvirt's event-loop thread: never block it with more libvirt calls.
        threading.Thread(target=self._auto_eject, args=(uuid, why), daemon=True, name="auto-eject").start()

    def _auto_eject(self, uuid: str, why: str) -> None:
        """One-shot: when a machine flagged "eject install media" reboots or stops, eject every
        CD, then clear the flag. Forced, because the guest is going down anyway."""
        try:
            d = self.conn.lookupByUUIDString(uuid)
            if not power.read_settings(d).get("auto_eject"):
                return
            up_since = self._started.get(uuid)
            if why == "reboot" and up_since and time.time() - up_since < self.AUTO_EJECT_GRACE:
                return  # a reset during early boot isn't the installer finishing
            res = self._eject_all(d, "auto" if d.isActive() else "config", force=True)
            if res["failed"]:
                log.warning("auto-eject for %s: %s", d.name(), res["results"])
                return  # keep the flag so the next reboot/shutdown tries again
            power.write_settings(d, {**power.read_settings(d), "auto_eject": False})
            log.info("auto-ejected install media of %s (%s)", d.name(), why)
        except (libvirt.libvirtError, VirtError):
            pass  # machine gone, or transient: nothing sensible to do
        except Exception:  # noqa: BLE001 — a background hook must never raise
            log.exception("auto-eject failed")

    def dom(self, ident: str) -> libvirt.virDomain:
        try:
            return self.conn.lookupByUUIDString(ident)
        except libvirt.libvirtError:
            try:
                return self.conn.lookupByName(ident)
            except libvirt.libvirtError as e:
                raise VirtError(f"Domain not found: {ident}") from e

    # ------------------------------------------------------------------ host
    def host(self) -> dict:
        c = self.conn
        info = c.getInfo()  # [model, memMB, cpus, mhz, nodes, sockets, cores, threads]
        try:
            mem = c.getMemoryStats(libvirt.VIR_NODE_MEMORY_STATS_ALL_CELLS)
            mem_total = mem.get("total", info[1] * 1024) * 1024
            mem_free = (mem.get("free", 0) + mem.get("buffers", 0) + mem.get("cached", 0)) * 1024
        except libvirt.libvirtError:
            mem_total = info[1] * 1024 * 1024
            try:
                mem_free = c.getFreeMemory()
            except libvirt.libvirtError:
                mem_free = 0
        cpu_pct = None
        try:
            s = c.getCPUStats(libvirt.VIR_NODE_CPU_STATS_ALL_CPUS)
            busy = s.get("kernel", 0) + s.get("user", 0)
            total = busy + s.get("idle", 0) + s.get("iowait", 0)
            if self._host_cpu_sample and total > self._host_cpu_sample[1]:
                pb, pt = self._host_cpu_sample
                cpu_pct = round(100 * (busy - pb) / (total - pt), 1)
            self._host_cpu_sample = (busy, total)
        except libvirt.libvirtError:
            pass
        lv = c.getLibVersion()
        try:
            hv = c.getVersion()
            hv_s = f"{hv // 1000000}.{hv // 1000 % 1000}.{hv % 1000}"
        except libvirt.libvirtError:
            hv_s = "?"
        doms = c.listAllDomains()
        running = sum(1 for d in doms if d.isActive())
        return {
            "hostname": c.getHostname(),
            "uri": self.uri,
            "hypervisor": c.getType(),
            "hypervisor_version": hv_s,
            "libvirt_version": f"{lv // 1000000}.{lv // 1000 % 1000}.{lv % 1000}",
            "cpu_model": info[0],
            "cpus": info[2],
            "mhz": info[3],
            "sockets": info[5],
            "cores": info[6],
            "threads": info[7],
            "mem_total": mem_total,
            "mem_free": mem_free,
            "cpu_pct": cpu_pct,
            "domains_total": len(doms),
            "domains_running": running,
            "kvm": os.path.exists("/dev/kvm"),
        }

    # --------------------------------------------------------------- domains
    def _cpu_pct(self, d: libvirt.virDomain, cpu_time: int, vcpus: int) -> float | None:
        key = d.UUIDString()
        now = time.monotonic()
        prev = self._cpu_samples.get(key)
        self._cpu_samples[key] = (now, cpu_time)
        if not prev or now <= prev[0]:
            return None
        pct = (cpu_time - prev[1]) / ((now - prev[0]) * 1e9 * max(vcpus, 1)) * 100
        return round(max(0.0, min(pct, 100.0)), 1)

    def _parse_xml(self, d: libvirt.virDomain, inactive=False) -> ET.Element:
        flags = libvirt.VIR_DOMAIN_XML_INACTIVE if inactive else 0
        return ET.fromstring(d.XMLDesc(flags))

    def domain_summary(self, d: libvirt.virDomain, detail=False) -> dict:
        state, _reason = d.state()
        info = d.info()  # state, maxMem KiB, mem KiB, vcpus, cpuTime ns
        active = d.isActive()
        root = self._parse_xml(d)
        disks, nics = [], []
        for disk in root.findall("./devices/disk"):
            src = disk.find("source")
            tgt = disk.find("target")
            drv = disk.find("driver")
            path = None
            if src is not None:
                path = src.get("file") or src.get("dev") or src.get("volume") or src.get("name")
            disks.append({
                "device": disk.get("device"),
                "target": tgt.get("dev") if tgt is not None else None,
                "bus": tgt.get("bus") if tgt is not None else None,
                "source": path,
                "format": drv.get("type") if drv is not None else None,
            })
        for nic in root.findall("./devices/interface"):
            src = nic.find("source")
            mac = nic.find("mac")
            model = nic.find("model")
            nics.append({
                "type": nic.get("type"),
                "source": (src.get("network") or src.get("bridge") or src.get("dev")) if src is not None else None,
                "mac": mac.get("address") if mac is not None else None,
                "model": model.get("type") if model is not None else None,
                "ips": [],
            })
        graphics = None
        g = root.find("./devices/graphics")
        if g is not None:
            graphics = {"type": g.get("type"), "port": g.get("port"), "listen": g.get("listen")}
        if active and nics:
            for source in (libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_AGENT,
                           libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_LEASE):
                try:
                    addrs = d.interfaceAddresses(source)
                except libvirt.libvirtError:
                    continue
                by_mac = {}
                for _ifname, v in (addrs or {}).items():
                    for a in v.get("addrs") or []:
                        by_mac.setdefault((v.get("hwaddr") or "").lower(), []).append(a["addr"])
                for n in nics:
                    n["ips"] = by_mac.get((n["mac"] or "").lower(), n["ips"])
                if any(n["ips"] for n in nics):
                    break
        try:
            autostart = bool(d.autostart())
        except libvirt.libvirtError:
            autostart = False
        os_el = root.find("./os")
        firmware = "uefi" if os_el is not None and (os_el.get("firmware") == "efi" or os_el.find("loader") is not None) else "bios"
        desc = root.findtext("./description") or ""
        out = {
            "uuid": d.UUIDString(),
            "name": d.name(),
            "state": STATE_NAMES.get(state, "unknown"),
            "active": bool(active),
            "persistent": bool(d.isPersistent()),
            "autostart": autostart,
            "vcpus": info[3],
            "memory": info[1] * 1024,
            "memory_used": info[2] * 1024 if active else 0,
            "cpu_pct": self._cpu_pct(d, info[4], info[3]) if active else None,
            "disks": disks,
            "nics": nics,
            "graphics": graphics,
            "firmware": firmware,
            "description": desc,
            "snapshot_count": self._safe(lambda: d.snapshotNum(), 0),
            "power": self.power.get(d.UUIDString()),
        }
        if detail:
            if active and out["persistent"]:
                # A live-only eject/insert leaves the saved config different; show that.
                try:
                    saved = {t: s for t, s in self._cdrom_sources(self._parse_xml(d, inactive=True))}
                    for x in out["disks"]:
                        if x["device"] == "cdrom":
                            x["config_source"] = saved.get(x["target"])
                except libvirt.libvirtError:
                    pass
            try:
                out["usb"] = self.usb.domain_usb(d)
            except (libvirt.libvirtError, VirtError):
                out["usb"] = []
            try:
                ips = {n["mac"]: n["ips"] for n in nics}
                rows = self.nics.domain_nics(d)
                for r in rows:
                    r["ips"] = ips.get(r["mac"], [])
                out["nic_rows"] = rows
            except (libvirt.libvirtError, VirtError):
                out["nic_rows"] = []
            out["settings"] = power.read_settings(d)
            out["arch"] = (os_el.find("type").get("arch") if os_el is not None and os_el.find("type") is not None else None)
            out["machine"] = (os_el.find("type").get("machine") if os_el is not None and os_el.find("type") is not None else None)
        return out

    @staticmethod
    def _safe(fn, default):
        try:
            return fn()
        except libvirt.libvirtError:
            return default

    def domains(self) -> list[dict]:
        out = []
        for d in self.conn.listAllDomains():
            try:
                out.append(self.domain_summary(d))
            except libvirt.libvirtError:
                continue  # domain vanished mid-listing
        out.sort(key=lambda x: (not x["active"], x["name"].lower()))
        return out

    def domain(self, ident: str) -> dict:
        return self.domain_summary(self.dom(ident), detail=True)

    def action(self, ident: str, action: str) -> dict | None:
        d = self.dom(ident)
        try:
            if action == "start":
                d.create()
            elif action in ("shutdown", "reboot"):
                try:
                    return self.power.request(d, action)
                except ValueError as e:
                    raise VirtError(f"Can't {action}: {e}") from e
            elif action == "destroy":
                d.destroy()
                self.power.dismiss(d.UUIDString())
            elif action == "reset":
                d.reset()
                self.power.dismiss(d.UUIDString())
            elif action == "power-force":
                self.power.force(d)
            elif action == "power-dismiss":
                self.power.dismiss(d.UUIDString())
            elif action == "suspend":
                d.suspend()
            elif action == "resume":
                d.resume()
            elif action == "autostart-on":
                d.setAutostart(1)
            elif action == "autostart-off":
                d.setAutostart(0)
            else:
                raise VirtError(f"Unknown action: {action}")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def get_settings(self, ident: str) -> dict:
        return power.read_settings(self.dom(ident))

    def set_settings(self, ident: str, new: dict) -> dict:
        d = self.dom(ident)
        cur = power.read_settings(d)
        if "power_timeout" in new:
            cur["power_timeout"] = max(15, min(int(new["power_timeout"]), 3600))
        if new.get("power_fallback") in ("ask", "force"):
            cur["power_fallback"] = new["power_fallback"]
        if "cad" in new:
            cur["cad"] = bool(new["cad"])
        if "auto_eject" in new:
            cur["auto_eject"] = bool(new["auto_eject"])
        if new.get("os") in ("linux", "windows", "other"):
            cur["os"] = new["os"]
        try:
            power.write_settings(d, cur)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        return cur

    def delete(self, ident: str, remove_storage: bool) -> None:
        d = self.dom(ident)
        root = self._parse_xml(d, inactive=True)
        try:
            if d.isActive():
                d.destroy()
            for snap in d.listAllSnapshots():
                try:
                    snap.delete(libvirt.VIR_DOMAIN_SNAPSHOT_DELETE_METADATA_ONLY)
                except libvirt.libvirtError:
                    pass
            flags = 0
            for f in ("VIR_DOMAIN_UNDEFINE_MANAGED_SAVE", "VIR_DOMAIN_UNDEFINE_NVRAM",
                      "VIR_DOMAIN_UNDEFINE_SNAPSHOTS_METADATA", "VIR_DOMAIN_UNDEFINE_CHECKPOINTS_METADATA"):
                flags |= getattr(libvirt, f, 0)
            try:
                d.undefineFlags(flags)
            except libvirt.libvirtError:
                d.undefine()
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        if remove_storage:
            for disk in root.findall("./devices/disk[@device='disk']"):
                src = disk.find("source")
                if src is None:
                    continue
                try:
                    if src.get("pool") and src.get("volume"):
                        vol = self.conn.storagePoolLookupByName(src.get("pool")).storageVolLookupByName(src.get("volume"))
                    elif src.get("file"):
                        vol = self.conn.storageVolLookupByPath(src.get("file"))
                    else:
                        continue
                    vol.delete(0)
                except libvirt.libvirtError:
                    pass  # not a managed volume; leave it alone

    def get_xml(self, ident: str) -> str:
        return self.dom(ident).XMLDesc(libvirt.VIR_DOMAIN_XML_INACTIVE | libvirt.VIR_DOMAIN_XML_SECURE)

    def set_xml(self, ident: str, xml: str) -> None:
        d = self.dom(ident)
        try:
            new_uuid = ET.fromstring(xml).findtext("uuid")
        except ET.ParseError as e:
            raise VirtError(f"Invalid XML: {e}") from e
        if new_uuid and new_uuid.lower() != d.UUIDString().lower():
            raise VirtError("UUID in XML does not match this domain")
        try:
            self.conn.defineXML(xml)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def update_resources(self, ident: str, vcpus: int | None, memory_mib: int | None) -> None:
        d = self.dom(ident)
        cfg = libvirt.VIR_DOMAIN_AFFECT_CONFIG
        try:
            if memory_mib:
                kib = int(memory_mib) * 1024
                d.setMemoryFlags(kib, cfg | libvirt.VIR_DOMAIN_MEM_MAXIMUM)
                d.setMemoryFlags(kib, cfg)
            if vcpus:
                d.setVcpusFlags(int(vcpus), cfg | libvirt.VIR_DOMAIN_VCPU_MAXIMUM)
                d.setVcpusFlags(int(vcpus), cfg)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    # ------------------------------------------------------------------ media
    @staticmethod
    def _cdrom_sources(root: ET.Element) -> list[tuple[str, str | None]]:
        """[(target, inserted path or None)] for every CD-ROM drive in a domain XML."""
        out = []
        for disk in root.findall("./devices/disk[@device='cdrom']"):
            t, src = disk.find("target"), disk.find("source")
            if t is None or not t.get("dev"):
                continue
            path = (src.get("file") or src.get("dev") or src.get("volume")) if src is not None else None
            out.append((t.get("dev"), path or None))
        return out

    @staticmethod
    def _tray_locked(msg: str) -> bool:
        return bool(re.search(r"\block(ed)?\b", msg, re.I))

    def change_media(self, ident: str, target: str, path: str | None,
                     scope: str = "auto", force: bool = False) -> dict:
        """Insert (``path``) or eject (``path`` empty) a disc.

        scope: auto/both (now *and* after restart, whichever exist), live (now only — the
        saved config keeps its disc, so it returns after a restart) or config (next start only).
        force: eject even if the guest has locked the tray (like the drive's physical lock).
        """
        return self._set_media(self.dom(ident), target, path, scope, force)

    def _set_media(self, d: libvirt.virDomain, target: str, path: str | None,
                   scope: str = "auto", force: bool = False) -> dict:
        if path:
            path = self.check_iso_path(path)
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        root = self._parse_xml(d, inactive=not live)
        for disk in root.findall("./devices/disk[@device='cdrom']"):
            t = disk.find("target")
            if t is None or t.get("dev") != target:
                continue
            for stale in disk.findall("source") + disk.findall("backingStore"):
                disk.remove(stale)
            if path:
                ET.SubElement(disk, "source", {"file": path})
            flags = (libvirt.VIR_DOMAIN_AFFECT_LIVE if live else 0) | (libvirt.VIR_DOMAIN_AFFECT_CONFIG if config else 0)
            if force and live:
                flags |= getattr(libvirt, "VIR_DOMAIN_DEVICE_MODIFY_FORCE", 4)
            try:
                d.updateDeviceFlags(ET.tostring(disk, encoding="unicode"), flags)
            except libvirt.libvirtError as e:
                msg = str(e)
                locked = live and not force and not path and self._tray_locked(msg)
                raise VirtError(msg, code="tray_locked" if locked else None) from e
            return {"target": target, "source": path or None, "live": live, "config": config}
        raise VirtError(f"No CD-ROM drive {target}")

    def eject_all(self, ident: str, scope: str = "auto", force: bool = False) -> dict:
        return self._eject_all(self.dom(ident), scope, force)

    def _eject_all(self, d: libvirt.virDomain, scope: str, force: bool) -> dict:
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        targets: list[str] = []
        for wanted, inactive in ((live, False), (config, True)):
            if wanted:
                for t, src in self._cdrom_sources(self._parse_xml(d, inactive=inactive)):
                    if src and t not in targets:
                        targets.append(t)
        results = []
        for t in targets:
            try:
                self._set_media(d, t, None, scope, force)
                results.append({"target": t, "ok": True})
            except VirtError as e:
                results.append({"target": t, "ok": False, "error": str(e), "code": e.code})
        failed = sum(1 for r in results if not r["ok"])
        return {"results": results, "ejected": len(results) - failed, "failed": failed}

    def _cdrom_index(self) -> list[dict]:
        """Every CD drive of every machine: what is in it now and what the saved config says."""
        out = []
        for d in self.conn.listAllDomains():
            try:
                active, persistent = bool(d.isActive()), bool(d.isPersistent())
                drives: dict[str, dict] = {}
                if active:
                    for t, src in self._cdrom_sources(self._parse_xml(d)):
                        drives.setdefault(t, {})["live"] = src
                if persistent:
                    for t, src in self._cdrom_sources(self._parse_xml(d, inactive=True)):
                        drives.setdefault(t, {})["config"] = src
                for t, x in drives.items():
                    out.append({"uuid": d.UUIDString(), "name": d.name(), "active": active,
                                "target": t, "live": x.get("live"), "config": x.get("config")})
            except libvirt.libvirtError:
                continue
        return out

    @staticmethod
    def _same_path(a: str | None, b: str | None) -> bool:
        return bool(a and b and os.path.normpath(a) == os.path.normpath(b))

    def iso_users(self, path: str) -> list[dict]:
        return [e for e in self._cdrom_index()
                if self._same_path(e["live"], path) or self._same_path(e["config"], path)]

    def eject_iso_everywhere(self, path: str, scope: str = "auto", force: bool = False) -> dict:
        """Take one ISO out of every drive that holds it (e.g. before deleting or replacing it).

        Only the place that actually holds this ISO is touched: a drive whose live disc is this
        ISO but whose saved config is another one keeps that other one.
        """
        if scope not in ("auto", "both", "live", "config"):
            raise VirtError(f"Unknown scope '{scope}'")
        want_live = scope in ("auto", "both", "live")
        want_cfg = scope in ("auto", "both", "config")
        results = []
        for u in self.iso_users(path):
            lv = want_live and self._same_path(u["live"], path)
            cf = want_cfg and self._same_path(u["config"], path)
            sub = "both" if lv and cf else "live" if lv else "config" if cf else None
            if sub is None:
                continue
            try:
                self._set_media(self.dom(u["uuid"]), u["target"], None, sub, force)
                results.append({"uuid": u["uuid"], "name": u["name"], "target": u["target"], "ok": True})
            except VirtError as e:
                results.append({"uuid": u["uuid"], "name": u["name"], "target": u["target"],
                                "ok": False, "error": str(e), "code": e.code})
        failed = sum(1 for r in results if not r["ok"])
        return {"results": results, "ejected": len(results) - failed, "failed": failed}

    def clone(self, ident: str, new_name: str) -> str:
        """Full clone: copies every managed disk volume and defines a new domain."""
        src = self.dom(ident)
        if src.isActive():
            raise VirtError("Shut the machine down before cloning")
        _validate_name(new_name)
        root = self._parse_xml(src, inactive=True)
        root.find("name").text = new_name
        u = root.find("uuid")
        if u is not None:
            root.remove(u)
        for iface in root.findall("./devices/interface"):
            m = iface.find("mac")
            if m is not None:
                iface.remove(m)
        nv = root.find("./os/nvram")
        if nv is not None:
            root.find("./os").remove(nv)
        devices = root.find("devices")
        for h in root.findall("./devices/hostdev[@type='usb']"):
            devices.remove(h)  # one physical device can't serve two machines
        for i, disk in enumerate(root.findall("./devices/disk[@device='disk']")):
            s = disk.find("source")
            if s is None or not s.get("file"):
                continue
            try:
                vol = self.conn.storageVolLookupByPath(s.get("file"))
            except libvirt.libvirtError:
                raise VirtError(f"Disk {s.get('file')} is not in a storage pool; cannot clone")
            pool = vol.storagePoolLookupByVolume()
            vroot = ET.fromstring(vol.XMLDesc(0))
            fmt = vroot.find("./target/format")
            fmt_t = fmt.get("type") if fmt is not None else "raw"
            ext = "qcow2" if fmt_t == "qcow2" else "img"
            newvol_xml = (f"<volume><name>{escape(new_name)}-disk{i}.{ext}</name>"
                          f"<capacity unit='bytes'>{vol.info()[1]}</capacity>"
                          f"<target><format type='{fmt_t}'/></target></volume>")
            try:
                newvol = pool.createXMLFrom(newvol_xml, vol, 0)
            except libvirt.libvirtError as e:
                raise VirtError(f"Disk copy failed: {e}") from e
            s.set("file", newvol.path())
        try:
            d = self.conn.defineXML(ET.tostring(root, encoding="unicode"))
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        return d.UUIDString()

    # ------------------------------------------------------------- snapshots
    def snapshots(self, ident: str) -> list[dict]:
        d = self.dom(ident)
        out = []
        try:
            current = d.snapshotCurrent().getName() if d.hasCurrentSnapshot() else None
        except libvirt.libvirtError:
            current = None
        for s in d.listAllSnapshots():
            r = ET.fromstring(s.getXMLDesc())
            out.append({
                "name": s.getName(),
                "description": r.findtext("description") or "",
                "state": r.findtext("state"),
                "created": int(r.findtext("creationTime") or 0),
                "parent": r.findtext("parent/name"),
                "current": s.getName() == current,
            })
        out.sort(key=lambda x: x["created"], reverse=True)
        return out

    def snapshot_create(self, ident: str, name: str, description: str) -> None:
        d = self.dom(ident)
        _validate_name(name)
        xml = (f"<domainsnapshot><name>{escape(name)}</name>"
               f"<description>{escape(description or '')}</description></domainsnapshot>")
        try:
            d.snapshotCreateXML(xml, 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def snapshot_revert(self, ident: str, name: str) -> None:
        d = self.dom(ident)
        try:
            d.revertToSnapshot(d.snapshotLookupByName(name), 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def snapshot_delete(self, ident: str, name: str) -> None:
        d = self.dom(ident)
        try:
            d.snapshotLookupByName(name).delete(0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    # --------------------------------------------------------------- storage
    def pools(self) -> list[dict]:
        out = []
        for p in self.conn.listAllStoragePools():
            active = bool(p.isActive())
            if active:
                try:
                    p.refresh(0)
                    self.pool_errors.pop(p.name(), None)
                except libvirt.libvirtError as e:
                    msg = str(e)
                    if "asynchronous jobs" not in msg:  # busy uploading: not an error
                        self.pool_errors[p.name()] = msg
                active = bool(p.isActive())  # a failed refresh can deactivate the pool
            _st, cap, alloc, avail = p.info()
            root = ET.fromstring(p.XMLDesc(0))
            out.append({
                "name": p.name(),
                "uuid": p.UUIDString(),
                "type": root.get("type"),
                "path": root.findtext("./target/path"),
                "active": active,
                "autostart": bool(self._safe(p.autostart, 0)),
                "capacity": cap,
                "allocation": alloc,
                "available": avail,
                "volumes": self._safe(p.numOfVolumes, 0) if active else 0,
                "error": self.pool_errors.get(p.name()),
            })
        out.sort(key=lambda x: x["name"])
        return out

    def pool(self, name: str) -> libvirt.virStoragePool:
        try:
            return self.conn.storagePoolLookupByName(name)
        except libvirt.libvirtError as e:
            raise VirtError(f"Pool not found: {name}") from e

    def pool_action(self, name: str, action: str) -> None:
        p = self.pool(name)
        try:
            if action == "start":
                p.create(0)
            elif action == "stop":
                p.destroy()
            elif action == "refresh":
                p.refresh(0)
            elif action == "autostart-on":
                p.setAutostart(1)
            elif action == "autostart-off":
                p.setAutostart(0)
            elif action == "delete":
                if p.isActive():
                    p.destroy()
                p.undefine()
            else:
                raise VirtError(f"Unknown action: {action}")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def pool_create_dir(self, name: str, path: str) -> None:
        _validate_name(name)
        if not path.startswith("/"):
            raise VirtError("Path must be absolute")
        xml = (f"<pool type='dir'><name>{escape(name)}</name>"
               f"<target><path>{escape(path)}</path></target></pool>")
        try:
            p = self.conn.storagePoolDefineXML(xml, 0)
            p.build(0)
            p.create(0)
            p.setAutostart(1)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volumes(self, pool: str) -> list[dict]:
        p = self.pool(pool)
        if not p.isActive():
            return []
        used = self._volume_users()
        out = []
        for v in p.listAllVolumes():
            try:
                _t, cap, alloc = v.info()
                root = ET.fromstring(v.XMLDesc(0))
            except libvirt.libvirtError:
                continue
            fmt = root.find("./target/format")
            out.append({
                "name": v.name(),
                "path": v.path(),
                "capacity": cap,
                "allocation": alloc,
                "format": fmt.get("type") if fmt is not None else None,
                "used_by": used.get(v.path(), []),
            })
        out.sort(key=lambda x: x["name"].lower())
        return out

    def _volume_users(self) -> dict[str, list[str]]:
        users: dict[str, list[str]] = {}
        for d in self.conn.listAllDomains():
            try:
                root = self._parse_xml(d, inactive=True)
            except libvirt.libvirtError:
                continue
            for s in root.findall("./devices/disk/source"):
                f = s.get("file")
                if f:
                    users.setdefault(f, []).append(d.name())
        return users

    # ------------------------------------------------------------ ISO library
    ISO_POOL_TYPES = ("dir", "fs", "netfs")

    def iso_library(self) -> dict:
        """All ISO images in every directory-backed pool.

        Uses libvirt's volume list *and* a direct directory scan, so images copied in
        by hand (or hidden by a failed pool refresh) still show up.
        """
        folders, isos, seen = [], [], set()
        for p in self.pools():
            if p["type"] not in self.ISO_POOL_TYPES or not p["path"]:
                continue
            found = []
            if p["active"]:
                try:
                    for v in self.volumes(p["name"]):
                        if v["format"] == "iso" or (v["name"].lower().endswith(".iso") and v["format"] in (None, "raw", "iso")):
                            found.append({"name": v["name"], "path": v["path"], "size": v["capacity"], "managed": True})
                except VirtError:
                    pass
            scan_error = None
            try:
                with os.scandir(p["path"]) as it:
                    for e in it:
                        if e.name.lower().endswith(".iso") and e.path not in {f["path"] for f in found}:
                            try:
                                if e.is_file():
                                    found.append({"name": e.name, "path": e.path, "size": e.stat().st_size, "managed": False})
                            except OSError:
                                continue
            except PermissionError:
                scan_error = "VirtDeck can't list this folder (permissions) — only libvirt's view is shown"
            except FileNotFoundError:
                scan_error = "Folder does not exist"
            except OSError as e:
                scan_error = str(e)
            found.sort(key=lambda f: f["name"].lower())
            for f in found:
                if f["path"] in seen:
                    continue
                seen.add(f["path"])
                isos.append({**f, "pool": p["name"], "folder": p["path"]})
            folders.append({"pool": p["name"], "path": p["path"], "active": p["active"],
                            "autostart": p["autostart"], "count": len(found),
                            "error": p.get("error") or (None if p["active"] else "Pool is inactive"),
                            "scan_error": scan_error})
        # Which machines currently have each image in a drive (live or saved).
        try:
            drives = self._cdrom_index()
        except libvirt.libvirtError:
            drives = []
        for iso in isos:
            users = {}
            for e in drives:
                if self._same_path(e["live"], iso["path"]) or self._same_path(e["config"], iso["path"]):
                    users[(e["uuid"], e["target"])] = {"uuid": e["uuid"], "name": e["name"],
                                                       "target": e["target"], "active": e["active"]}
            iso["in_drives"] = list(users.values())
        return {"folders": folders, "isos": isos}

    def isos(self) -> list[dict]:
        return self.iso_library()["isos"]

    def iso_folder_add(self, path: str, create: bool = False) -> str:
        path = os.path.normpath((path or "").strip())
        if not path.startswith("/") or path == "/":
            raise VirtError("Enter an absolute folder path, e.g. /srv/isos")
        for p in self.conn.listAllStoragePools():
            tp = ET.fromstring(p.XMLDesc(0)).findtext("./target/path")
            if tp and os.path.normpath(tp) == path:
                if not p.isActive():
                    try:
                        p.create(0)
                    except libvirt.libvirtError as e:
                        raise VirtError(f"Folder is already pool '{p.name()}' but it won't start: {e}") from e
                return p.name()
        import re
        base = re.sub(r"[^A-Za-z0-9._-]", "-", os.path.basename(path)).strip("-.") or "folder"
        names = {p.name() for p in self.conn.listAllStoragePools()}
        name, i = f"iso-{base}"[:50], 2
        while name in names:
            name, i = f"iso-{base}-{i}"[:50], i + 1
        xml = (f"<pool type='dir'><name>{escape(name)}</name>"
               f"<target><path>{escape(path)}</path></target></pool>")
        try:
            p = self.conn.storagePoolDefineXML(xml, 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        try:
            if create:
                p.build(0)
            p.create(0)
            p.setAutostart(1)
        except libvirt.libvirtError as e:
            try:
                p.undefine()
            except libvirt.libvirtError:
                pass
            msg = str(e)
            if "No such file" in msg or "cannot open" in msg.lower():
                raise VirtError(f"{path} doesn't exist on the host (tick 'Create folder' to make it)") from e
            raise VirtError(msg) from e
        return name

    def iso_folder_remove(self, pool: str) -> None:
        """Forget a folder (undefine the pool). Files are never touched."""
        p = self.pool(pool)
        try:
            if p.isActive():
                p.destroy()
            p.undefine()
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def check_iso_path(self, path: str) -> str:
        path = os.path.normpath((path or "").strip())
        if not path.startswith("/"):
            raise VirtError("ISO path must be absolute, e.g. /srv/isos/debian.iso")
        try:
            self.conn.storageVolLookupByPath(path)
            return path
        except libvirt.libvirtError:
            pass
        try:
            if os.path.isfile(path):
                return path
            if os.path.isdir(os.path.dirname(path)) and os.access(os.path.dirname(path), os.R_OK | os.X_OK):
                raise VirtError(f"ISO not found: {path}")
        except PermissionError:
            pass
        return path  # can't verify from here (folder not readable by VirtDeck); libvirt checks at start

    def volume_create(self, pool: str, name: str, size_gib: float, fmt: str = "qcow2") -> str:
        p = self.pool(pool)
        if fmt not in ("qcow2", "raw"):
            raise VirtError("Format must be qcow2 or raw")
        if "/" in name or not name:
            raise VirtError("Invalid volume name")
        size = int(float(size_gib) * 1024 ** 3)
        alloc = 0
        xml = (f"<volume><name>{escape(name)}</name>"
               f"<capacity unit='bytes'>{size}</capacity><allocation unit='bytes'>{alloc}</allocation>"
               f"<target><format type='{fmt}'/></target></volume>")
        try:
            return p.createXML(xml, 0).path()
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volume_delete(self, pool: str, name: str) -> None:
        try:
            v = self.pool(pool).storageVolLookupByName(name)
            users = self._volume_users().get(v.path())
            if users:
                raise VirtError(f"Volume is in use by: {', '.join(users)}")
            v.delete(0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volume_resize(self, pool: str, name: str, size_gib: float) -> None:
        try:
            v = self.pool(pool).storageVolLookupByName(name)
            v.resize(int(float(size_gib) * 1024 ** 3), 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volume_upload(self, pool: str, name: str, size: int, chunks) -> str:
        """Stream bytes from `chunks` (iterable of bytes) into a new raw volume."""
        p = self.pool(pool)
        if "/" in name or not name:
            raise VirtError("Invalid volume name")
        xml = (f"<volume><name>{escape(name)}</name><capacity unit='bytes'>{int(size)}</capacity>"
               f"<target><format type='raw'/></target></volume>")
        try:
            vol = p.createXML(xml, 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        st = self.conn.newStream(0)
        try:
            vol.upload(st, 0, int(size), 0)
            for chunk in chunks:
                if chunk:
                    _send_all(st, chunk)
            st.finish()
        except Exception as e:
            try:
                st.abort()
            except libvirt.libvirtError:
                pass
            try:
                vol.delete(0)
            except libvirt.libvirtError:
                pass
            raise VirtError(f"Upload failed: {e}") from e
        return vol.path()

    def start_download(self, pool: str, name: str, url: str) -> str:
        """Download a URL into a pool in a background thread. Returns job id."""
        import urllib.request

        if not url.startswith(("http://", "https://")):
            raise VirtError("Only http(s) URLs are supported")
        if not name:
            name = url.rstrip("/").rsplit("/", 1)[-1].split("?")[0] or "download.iso"
        if "/" in name:
            raise VirtError("Invalid volume name")
        self.pool(pool)
        job_id = uuidlib.uuid4().hex[:12]
        job = {"id": job_id, "kind": "download", "pool": pool, "name": name, "url": url,
               "done": 0, "total": 0, "status": "running", "error": None, "started": time.time()}
        self.jobs[job_id] = job

        def run():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "VirtDeck/1.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    total = int(r.headers.get("Content-Length") or 0)
                    if not total:
                        raise VirtError("Server did not report file size (Content-Length)")
                    job["total"] = total

                    def gen():
                        while True:
                            b = r.read(1024 * 1024)
                            if not b:
                                break
                            job["done"] += len(b)
                            yield b
                    self.volume_upload(pool, name, total, gen())
                job["status"] = "done"
            except Exception as e:  # noqa: BLE001
                job["status"] = "error"
                job["error"] = str(e)

        threading.Thread(target=run, daemon=True).start()
        return job_id

    # -------------------------------------------------------------- networks
    def networks(self) -> list[dict]:
        out = []
        for n in self.conn.listAllNetworks():
            root = ET.fromstring(n.XMLDesc(0))
            fwd = root.find("forward")
            ip = root.find("ip")
            dhcp = ip.find("dhcp/range") if ip is not None else None
            out.append({
                "name": n.name(),
                "uuid": n.UUIDString(),
                "active": bool(n.isActive()),
                "autostart": bool(self._safe(n.autostart, 0)),
                "bridge": self._safe(n.bridgeName, None) or (root.find("bridge").get("name") if root.find("bridge") is not None else None),
                "mode": fwd.get("mode", "nat") if fwd is not None else "isolated",
                "address": ip.get("address") if ip is not None else None,
                "netmask": ip.get("netmask") or ip.get("prefix") if ip is not None else None,
                "dhcp": f"{dhcp.get('start')} – {dhcp.get('end')}" if dhcp is not None else None,
            })
        out.sort(key=lambda x: x["name"])
        return out

    def network(self, name: str) -> libvirt.virNetwork:
        try:
            return self.conn.networkLookupByName(name)
        except libvirt.libvirtError as e:
            raise VirtError(f"Network not found: {name}") from e

    def network_action(self, name: str, action: str) -> None:
        n = self.network(name)
        try:
            if action == "start":
                n.create()
            elif action == "stop":
                n.destroy()
            elif action == "autostart-on":
                n.setAutostart(1)
            elif action == "autostart-off":
                n.setAutostart(0)
            elif action == "delete":
                if n.isActive():
                    n.destroy()
                n.undefine()
            else:
                raise VirtError(f"Unknown action: {action}")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def network_leases(self, name: str) -> list[dict]:
        n = self.network(name)
        if not n.isActive():
            return []
        try:
            return [{"mac": l.get("mac"), "ip": l.get("ipaddr"), "hostname": l.get("hostname"),
                     "expires": l.get("expirytime")} for l in n.DHCPLeases()]
        except libvirt.libvirtError:
            return []

    def network_create(self, name: str, mode: str, cidr: str | None, bridge: str | None) -> None:
        import ipaddress

        _validate_name(name)
        if mode in ("nat", "isolated", "route"):
            try:
                net = ipaddress.IPv4Network(cidr or "", strict=False)
            except ValueError as e:
                raise VirtError(f"Invalid subnet: {e}") from e
            hosts = list(net.hosts())
            if len(hosts) < 4:
                raise VirtError("Subnet too small")
            gw, start, end = hosts[0], hosts[1], hosts[-1]
            fwd = "" if mode == "isolated" else f"<forward mode='{mode}'/>"
            xml = (f"<network><name>{escape(name)}</name>{fwd}"
                   f"<bridge stp='on' delay='0'/>"
                   f"<ip address='{gw}' netmask='{net.netmask}'>"
                   f"<dhcp><range start='{start}' end='{end}'/></dhcp></ip></network>")
        elif mode == "bridge":
            if not bridge:
                raise VirtError("Host bridge name required (e.g. br0)")
            xml = (f"<network><name>{escape(name)}</name><forward mode='bridge'/>"
                   f"<bridge name='{escape(bridge)}'/></network>")
        else:
            raise VirtError("Unknown network mode")
        try:
            n = self.conn.networkDefineXML(xml)
            n.create()
            n.setAutostart(1)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    # ---------------------------------------------------------- create VM
    def create_domain(self, spec: dict) -> str:
        name = spec.get("name", "").strip()
        _validate_name(name)
        try:
            self.conn.lookupByName(name)
            raise VirtError(f"A machine named '{name}' already exists")
        except libvirt.libvirtError:
            pass
        mem_mib = int(spec.get("memory", 2048))
        vcpus = int(spec.get("vcpus", 2))
        os_type = spec.get("os", "linux")
        windows = os_type == "windows"
        firmware = spec.get("firmware", "bios")
        iso = self.check_iso_path(spec["iso"]) if spec.get("iso") else None
        network = spec.get("network") or None
        disk_path = spec.get("disk_path") or None

        if not disk_path and float(spec.get("disk_size", 0) or 0) > 0:
            pool = spec.get("pool") or "default"
            existing = {v.name() for v in self.pool(pool).listAllVolumes()} if self.pool(pool).isActive() else set()
            vol_name, n = f"{name}.qcow2", 2
            while vol_name in existing:  # e.g. a leftover disk from a deleted VM
                vol_name, n = f"{name}-{n}.qcow2", n + 1
            disk_path = self.volume_create(pool, vol_name, float(spec["disk_size"]), "qcow2")

        caps = ET.fromstring(self.conn.getCapabilities())
        arch = caps.findtext("./host/cpu/arch") or "x86_64"
        dom_type = "kvm" if self.conn.getType() == "QEMU" and os.path.exists("/dev/kvm") else (
            "test" if self.conn.getType() == "Test" else "qemu")

        bus = "sata" if windows else "virtio"
        nic_model = "e1000e" if windows else "virtio"
        devices = []
        if disk_path:
            fmt = "qcow2" if disk_path.endswith(".qcow2") else "raw"
            devices.append(
                f"<disk type='file' device='disk'><driver name='qemu' type='{fmt}' discard='unmap'/>"
                f"<source file='{escape(disk_path)}'/><target dev='{'sda' if windows else 'vda'}' bus='{bus}'/>"
                f"<boot order='2'/></disk>")
        cd_src = f"<source file='{escape(iso)}'/>" if iso else ""
        devices.append(
            f"<disk type='file' device='cdrom'><driver name='qemu' type='raw'/>{cd_src}"
            f"<target dev='sdb' bus='sata'/><readonly/><boot order='1'/></disk>")
        if network:
            kind, _, val = network.partition(":")
            if kind == "bridge":
                devices.append(f"<interface type='bridge'><source bridge='{escape(val)}'/><model type='{nic_model}'/></interface>")
            else:
                devices.append(f"<interface type='network'><source network='{escape(val or kind)}'/><model type='{nic_model}'/></interface>")
        devices += [
            "<controller type='usb' model='qemu-xhci'/>",
            # spare PCIe slots on q35 so NICs/disks can be hot-plugged later
            # pcie-root must be index 0; spare hot-plug ports are added after libvirt has
            # placed the machine's own devices (see below), so they really stay free
            *(["<controller type='pci' index='0' model='pcie-root'/>"] if dom_type != "test" else []),
            "<input type='tablet' bus='usb'/>",
            "<graphics type='vnc' port='-1' autoport='yes' listen='127.0.0.1'><listen type='address' address='127.0.0.1'/></graphics>",
            f"<video><model type='{'vga' if windows else 'virtio'}'/></video>",
            "<channel type='unix'><target type='virtio' name='org.qemu.guest_agent.0'/></channel>",
            "<memballoon model='virtio'/>",
            "<rng model='virtio'><backend model='random'>/dev/urandom</backend></rng>",
            "<console type='pty'/>",
        ]
        features = "<acpi/><apic/>"
        clock = "<clock offset='utc'/>"
        if windows:
            features += "<hyperv><relaxed state='on'/><vapic state='on'/><spinlocks state='on' retries='8191'/></hyperv>"
            clock = "<clock offset='localtime'><timer name='hypervclock' present='yes'/></clock>"
        fw_attr = " firmware='efi'" if firmware == "uefi" else ""
        cpu = "<cpu mode='host-passthrough' check='none'/>" if dom_type == "kvm" else ""
        if dom_type == "test":
            devices = [x for x in devices if x.startswith(("<disk", "<interface"))]
        xml = f"""<domain type='{dom_type}'>
  <name>{escape(name)}</name>
  <description>{escape(spec.get('description', ''))}</description>
  <memory unit='MiB'>{mem_mib}</memory>
  <currentMemory unit='MiB'>{mem_mib}</currentMemory>
  <vcpu placement='static'>{vcpus}</vcpu>
  <os{fw_attr}><type arch='{arch}' machine='{'q35' if dom_type != 'test' else 'pc'}'>hvm</type></os>
  <features>{features}</features>
  {cpu}
  {clock}
  <on_poweroff>destroy</on_poweroff><on_reboot>restart</on_reboot><on_crash>destroy</on_crash>
  <devices>
    {''.join(devices)}
  </devices>
</domain>"""
        try:
            d = self.conn.defineXML(xml)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        if dom_type != "test":
            self.nics._add_spare_ports(d)  # free PCIe slots for hot-plugging NICs/disks later
        try:
            power.write_settings(d, {**power.DEFAULTS, "os": os_type,
                                     "power_fallback": spec.get("power_fallback") if spec.get("power_fallback") in ("ask", "force") else "ask",
                                     "power_timeout": int(spec.get("power_timeout") or 90),
                                     "auto_eject": bool(spec.get("auto_eject")) and bool(iso)})
        except (libvirt.libvirtError, ValueError):
            pass
        if spec.get("autostart"):
            self._safe(lambda: d.setAutostart(1), None)
        if spec.get("start", True):
            try:
                d.create()
            except libvirt.libvirtError as e:
                raise VirtError(f"Machine defined but failed to start: {e}") from e
        return d.UUIDString()

    # ------------------------------------------------------------- NICs
    def _nic_call(self, fn, *a):
        try:
            return fn(*a)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def nic_sources(self) -> dict:
        return self._nic_call(self.nics.sources)

    def nic_add(self, ident: str, b: dict) -> dict:
        return self._nic_call(self.nics.add, ident, b, b.get("scope") or "auto")

    def nic_update(self, ident: str, mac: str, b: dict) -> dict:
        return self._nic_call(self.nics.update, ident, mac, b, b.get("scope") or "auto")

    def nic_remove(self, ident: str, mac: str, scope: str) -> dict:
        return self._nic_call(self.nics.remove, ident, mac, scope or "auto")

    def host_nics(self) -> list[dict]:
        return self._nic_call(self.nics.host_nics)

    # ------------------------------------------------------------------- USB
    def usb_devices(self) -> dict:
        try:
            return self.usb.host_devices()
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def usb_attach(self, ident: str, b: dict) -> dict:
        try:
            return self.usb.attach(ident, b.get("vendor"), b.get("product"), b.get("bus"), b.get("device"),
                                   b.get("scope") or "auto", bool(b.get("move")))
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def usb_detach(self, ident: str, b: dict) -> dict:
        try:
            return self.usb.detach(ident, b.get("vendor"), b.get("product"), b.get("bus"), b.get("device"),
                                   b.get("scope") or "auto")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    # ------------------------------------------------------------ console
    def vnc_target(self, ident: str) -> tuple[str, int]:
        d = self.dom(ident)
        if not d.isActive():
            raise VirtError("Machine is not running")
        g = self._parse_xml(d).find("./devices/graphics[@type='vnc']")
        if g is None:
            raise VirtError("Machine has no VNC display")
        port = int(g.get("port") or -1)
        if port <= 0:
            raise VirtError("VNC port not allocated yet")
        listen = g.get("listen") or "127.0.0.1"
        if listen in ("0.0.0.0", "::", ""):
            listen = "127.0.0.1"
        return listen, port


def _send_all(st: libvirt.virStream, data: bytes) -> None:
    view = memoryview(data)
    while view:
        n = st.send(bytes(view[:262144]))
        if n < 0:
            raise VirtError("stream send failed")
        view = view[n:]


def _validate_name(name: str) -> None:
    import re
    if not name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}", name):
        raise VirtError("Names may contain letters, digits, '.', '_' and '-' (max 63 chars)")
