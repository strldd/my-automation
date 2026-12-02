"""Share host USB devices with guests (libvirt <hostdev type='usb'> passthrough).

* Host devices come from libvirt's node-device API, so this works on any libvirt URI
  (including remote ones) and needs no extra privileges beyond what VirtDeck already has.
* Devices are attached **by vendor:product id** so the assignment survives unplugging and
  re-plugging. A live hot-plug is additionally pinned to the exact bus/device the user
  picked, so two identical gadgets can be told apart. That address is never saved:
  USB device numbers change on every re-plug.
* A physical device can only belong to one running guest. VirtDeck checks that up front
  and can optionally take a device away from the guest that holds it.
"""
from __future__ import annotations

import os
import re
import threading
import time
import xml.etree.ElementTree as ET

import libvirt

from .common import VirtError, resolve_scope

_HEX = re.compile(r"^(?:0x)?([0-9a-fA-F]{1,4})$")
_HUB_WORD = re.compile(r"\bhub\b", re.I)
LINUX_FOUNDATION = 0x1D6B  # vendor of the virtual root hubs (xHCI/EHCI/UHCI) — never useful to pass through
_FLAG_LIVE = getattr(libvirt, "VIR_DOMAIN_AFFECT_LIVE", 1)
_FLAG_CONFIG = getattr(libvirt, "VIR_DOMAIN_AFFECT_CONFIG", 2)


def norm_id(v) -> str:
    """'1D6B' / '0x1d6b' / 7531 → '0x1d6b'."""
    if isinstance(v, int):
        if not 0 <= v <= 0xFFFF:
            raise VirtError(f"'{v}' is not a USB vendor/product id")
        return f"0x{v:04x}"
    m = _HEX.match(str(v or "").strip())
    if not m:
        raise VirtError(f"'{v}' is not a USB vendor/product id (expected 4 hex digits)")
    return f"0x{int(m.group(1), 16):04x}"


def _opt_int(v, what: str) -> int | None:
    if v in (None, ""):
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise VirtError(f"USB {what} must be a number") from None
    if not 0 < n < 1000:
        raise VirtError(f"USB {what} out of range")
    return n


def _to_int(s) -> int | None:
    try:
        return int(str(s).strip(), 0)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- parsing
def parse_nodedev(xml: str) -> dict | None:
    """One libvirt node-device XML → a plain dict, or None if it isn't a usable USB device."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    cap = root.find("./capability[@type='usb_device']")
    if cap is None:
        return None
    v, p = cap.find("vendor"), cap.find("product")
    if v is None or p is None:
        return None
    try:
        vid, pid = norm_id(v.get("id")), norm_id(p.get("id"))
    except VirtError:
        return None
    vname, pname = (v.text or "").strip(), (p.text or "").strip()
    vint, pint = int(vid, 16), int(pid, 16)
    cls = (cap.findtext("class") or "").strip()
    path = (root.findtext("path") or "").strip()
    label = pname or "USB device"
    if vname and vname.lower() not in label.lower():
        label = f"{vname} {label}"
    return {
        "name": (root.findtext("name") or "").strip(),
        "vendor": vid, "product": pid,
        "id": f"{vid[2:]}:{pid[2:]}",
        "vendor_name": vname, "product_name": pname, "label": label,
        "bus": _to_int(cap.findtext("bus")), "device": _to_int(cap.findtext("device")),
        "port": os.path.basename(path) if path else "",
        "root_hub": vint == LINUX_FOUNDATION and pint in (1, 2, 3),
        "hub": cls == "9" or bool(_HUB_WORD.search(pname)) or (vint == LINUX_FOUNDATION and pint in (1, 2, 3)),
    }


def parse_hostdevs(root: ET.Element) -> list[dict]:
    """USB <hostdev> entries of a domain XML (ids/addresses only; the element is kept as 'el')."""
    out = []
    for h in root.findall("./devices/hostdev[@type='usb']"):
        if h.get("mode", "subsystem") != "subsystem":
            continue
        src = h.find("source")
        if src is None:
            continue
        v, p, a = src.find("vendor"), src.find("product"), src.find("address")
        try:
            vid = norm_id(v.get("id")) if v is not None and v.get("id") else None
            pid = norm_id(p.get("id")) if p is not None and p.get("id") else None
        except VirtError:
            continue
        out.append({
            "vendor": vid, "product": pid,
            "bus": _to_int(a.get("bus")) if a is not None else None,
            "device": _to_int(a.get("device")) if a is not None else None,
            "startup": src.get("startupPolicy") or "mandatory",
            "el": h,
        })
    return out


def same_device(h: dict, vendor: str | None, product: str | None, bus: int | None, device: int | None) -> bool:
    """Does domain hostdev ``h`` refer to the physical device (vendor, product, bus, device)?

    A hostdev that carries a bus/device address (every *live* one does) pins one exact device;
    one that doesn't (saved configuration) matches any device with the same ids.
    """
    h_addr = h["bus"] is not None and h["device"] is not None
    if h_addr and bus is not None and device is not None:
        if (h["bus"], h["device"]) != (bus, device):
            return False
        if h["vendor"] and vendor and (h["vendor"], h["product"]) != (vendor, product):
            return False
        return True
    if h["vendor"] is None:  # address-only entry: nothing to compare ids with
        return h_addr and bus is not None and (h["bus"], h["device"]) == (bus, device)
    return vendor is not None and (h["vendor"], h["product"]) == (vendor, product)


def pick(items: list[dict], vendor, product, bus, device) -> dict | None:
    """Best matching hostdev. With a pinned bus/device an address-carrying entry must match
    that exact device (never a look-alike); entries without an address match by ids."""
    pinned = bus is not None and device is not None
    if pinned:
        for h in items:
            if h["bus"] is not None and h["device"] is not None and same_device(h, vendor, product, bus, device):
                return h
    for h in items:
        if pinned and h["bus"] is not None and h["device"] is not None:
            continue
        if same_device(h, vendor, product, None, None):
            return h
    return None


def hostdev_xml(vendor: str, product: str, bus: int | None = None, device: int | None = None,
                startup_optional: bool = False) -> str:
    policy = " startupPolicy='optional'" if startup_optional else ""
    addr = f"<address bus='{bus}' device='{device}'/>" if bus is not None and device is not None else ""
    return (f"<hostdev mode='subsystem' type='usb' managed='yes'><source{policy}>"
            f"<vendor id='{vendor}'/><product id='{product}'/>{addr}</source></hostdev>")


# ------------------------------------------------------------------- ops
class UsbOps:
    CACHE_TTL = 2.0  # seconds; the VM page polls every few seconds and each poll needs device names

    def __init__(self, virt):
        self.virt = virt
        self._cache: tuple[float, list[dict], str | None] = (0.0, [], None)
        self._lock = threading.Lock()

    # -------------------------------------------------------- host side
    def _host_list(self, fresh: bool = False) -> tuple[list[dict], str | None]:
        with self._lock:
            ts, devs, err = self._cache
            if not fresh and time.time() - ts < self.CACHE_TTL:
                return devs, err
            devs, err = [], None
            try:
                nds = self.virt.conn.listAllDevices(libvirt.VIR_CONNECT_LIST_NODE_DEVICES_CAP_USB_DEV)
            except libvirt.libvirtError as e:
                nds, err = [], str(e)
            except AttributeError:  # very old bindings
                nds, err = [], "This libvirt build can't enumerate USB devices"
            for nd in nds:
                try:
                    info = parse_nodedev(nd.XMLDesc(0))
                except libvirt.libvirtError:
                    continue  # unplugged while we were looking
                if info and not info["root_hub"]:
                    devs.append(info)
            devs.sort(key=lambda x: (x["bus"] or 0, x["device"] or 0))
            self._cache = (time.time(), devs, err)
            return devs, err

    def _usage(self) -> list[dict]:
        """For every domain: its live and saved USB hostdevs."""
        out = []
        for d in self.virt.conn.listAllDomains():
            try:
                active, persistent = bool(d.isActive()), bool(d.isPersistent())
                live = parse_hostdevs(self.virt._parse_xml(d)) if active else []
                cfg = parse_hostdevs(self.virt._parse_xml(d, inactive=True)) if persistent else []
                out.append({"uuid": d.UUIDString(), "name": d.name(), "active": active,
                            "live": live, "config": cfg})
            except libvirt.libvirtError:
                continue  # vanished mid-listing
        return out

    def host_devices(self) -> dict:
        devs, err = self._host_list(fresh=True)
        usage = self._usage()
        for dev in devs:
            dev["used_by"] = []
            for vm in usage:
                lv = any(same_device(h, dev["vendor"], dev["product"], dev["bus"], dev["device"]) for h in vm["live"])
                cf = any(same_device(h, dev["vendor"], dev["product"], dev["bus"], dev["device"]) for h in vm["config"])
                if lv or cf:
                    dev["used_by"].append({"uuid": vm["uuid"], "name": vm["name"], "active": vm["active"],
                                           "live": lv, "config": cf})
        return {"devices": devs, "supported": err is None, "error": err}

    # ----------------------------------------------------- per-VM side
    def domain_usb(self, d) -> list[dict]:
        """USB devices assigned to one machine, live and saved merged into one list."""
        v = self.virt
        live = parse_hostdevs(v._parse_xml(d)) if d.isActive() else []
        cfg = parse_hostdevs(v._parse_xml(d, inactive=True)) if d.isPersistent() else []
        entries, used = [], set()
        for c in cfg:
            match = None
            for i, l in enumerate(live):
                if i in used:
                    continue
                if same_device(c, l["vendor"], l["product"], l["bus"], l["device"]):
                    match = i
                    break
            if match is not None:
                used.add(match)
                l = live[match]
                entries.append({**{k: l[k] for k in ("vendor", "product", "bus", "device")},
                                "live": True, "config": True, "startup": c["startup"]})
            else:
                entries.append({**{k: c[k] for k in ("vendor", "product", "bus", "device")},
                                "live": False, "config": True, "startup": c["startup"]})
        for i, l in enumerate(live):
            if i not in used:
                entries.append({**{k: l[k] for k in ("vendor", "product", "bus", "device")},
                                "live": True, "config": False, "startup": l["startup"]})
        host, _err = self._host_list()
        for e in entries:
            hit = next((x for x in host if same_device(
                {"vendor": e["vendor"], "product": e["product"], "bus": e["bus"], "device": e["device"]},
                x["vendor"], x["product"], x["bus"], x["device"])), None)
            e["present"] = hit is not None
            e["label"] = hit["label"] if hit else ""
            e["port"] = hit["port"] if hit else ""
            e["id"] = f"{e['vendor'][2:]}:{e['product'][2:]}" if e["vendor"] else f"bus {e['bus']} dev {e['device']}"
        entries.sort(key=lambda e: (e["id"], e["bus"] or 0, e["device"] or 0))
        return entries

    # ---------------------------------------------------------- attach
    @staticmethod
    def _check_controller(root: ET.Element) -> None:
        ctrls = root.findall("./devices/controller[@type='usb']")
        if ctrls and all(c.get("model") == "none" for c in ctrls):
            raise VirtError("USB is switched off for this machine (its USB controller model is “none”). "
                            "Edit the XML to use e.g. <controller type='usb' model='qemu-xhci'/>, then restart it.")

    def _live_holders(self, vendor, product, bus, device, exclude_uuid: str) -> list[tuple[object, dict]]:
        out = []
        for d in self.virt.conn.listAllDomains():
            try:
                if d.UUIDString() == exclude_uuid or not d.isActive():
                    continue
                hit = pick(parse_hostdevs(self.virt._parse_xml(d)), vendor, product, bus, device)
            except libvirt.libvirtError:
                continue
            if hit is not None:
                out.append((d, hit))
        return out

    def attach(self, ident: str, vendor, product, bus=None, device=None, scope: str = "auto",
               move: bool = False) -> dict:
        v = self.virt
        d = v.dom(ident)
        vendor, product = norm_id(vendor), norm_id(product)
        bus, device = _opt_int(bus, "bus"), _opt_int(device, "device")
        if (bus is None) != (device is None):
            raise VirtError("Give both the USB bus and device number, or neither")
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        self._check_controller(v._parse_xml(d, inactive=not live))

        # What is already there?
        have_live = live and pick(parse_hostdevs(v._parse_xml(d)), vendor, product, bus, device) is not None
        have_cfg = config and pick(parse_hostdevs(v._parse_xml(d, inactive=True)), vendor, product, None, None) is not None
        do_live, do_cfg = live and not have_live, config and not have_cfg
        if not (do_live or do_cfg):
            raise VirtError("That device is already assigned to this machine")

        # A saved assignment is by vendor:product. With several identical devices plugged in it
        # is ambiguous, and libvirt then refuses to *start* the machine. Don't set that trap.
        config_skipped = None
        twins = [x for x in self._host_list(fresh=True)[0] if (x["vendor"], x["product"]) == (vendor, product)]
        if do_cfg and len(twins) > 1:
            config_skipped = (f"{len(twins)} identical devices are plugged in, so a saved assignment couldn't tell "
                               "them apart and the machine might fail to start")
            if not do_live:
                raise VirtError(config_skipped.capitalize() + ". Unplug the others, or share it while the machine is running.")
            do_cfg = False

        # A physical device can only serve one running guest.
        moved: list[str] = []
        if do_live:
            holders = self._live_holders(vendor, product, bus, device, d.UUIDString())
            if holders and not move:
                names = ", ".join(sorted({h.name() for h, _ in holders}))
                raise VirtError(f"This device is in use by the running machine {names}. "
                                "Detach it there first, or choose to take it over.", code="usb_busy")
            for other, hit in holders:
                try:
                    other.detachDeviceFlags(ET.tostring(hit["el"], encoding="unicode"), _FLAG_LIVE)
                    moved.append(other.name())
                except libvirt.libvirtError as e:
                    raise VirtError(f"Couldn't take the device from {other.name()}: {e}") from e

        done = {"live": False, "config": False}
        try:
            if do_live:
                # Pin the exact device the user picked (matters with several identical ones).
                d.attachDeviceFlags(hostdev_xml(vendor, product, bus, device), _FLAG_LIVE)
                done["live"] = True
            if do_cfg:
                # Saved by id only (addresses change on re-plug); 'optional' = the machine still
                # starts when the device isn't plugged in.
                d.attachDeviceFlags(hostdev_xml(vendor, product, startup_optional=True), _FLAG_CONFIG)
                done["config"] = True
        except libvirt.libvirtError as e:
            msg = str(e)
            tail = " The device was attached to the running machine but couldn't be saved." if done["live"] else ""
            raise VirtError(msg + tail, code="usb_busy" if "in use" in msg.lower() else None) from e
        self._cache = (0.0, [], None)
        return {**done, "moved_from": moved, "config_skipped": config_skipped}

    # ---------------------------------------------------------- detach
    def detach(self, ident: str, vendor, product, bus=None, device=None, scope: str = "auto") -> dict:
        v = self.virt
        d = v.dom(ident)
        vendor = norm_id(vendor) if vendor not in (None, "") else None
        product = norm_id(product) if product not in (None, "") else None
        bus, device = _opt_int(bus, "bus"), _opt_int(device, "device")
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        done = {"live": False, "config": False}
        try:
            if live:
                hit = pick(parse_hostdevs(v._parse_xml(d)), vendor, product, bus, device)
                if hit is not None:
                    d.detachDeviceFlags(ET.tostring(hit["el"], encoding="unicode"), _FLAG_LIVE)
                    done["live"] = True
            if config:
                hit = pick(parse_hostdevs(v._parse_xml(d, inactive=True)), vendor, product, bus, device)
                if hit is not None:
                    d.detachDeviceFlags(ET.tostring(hit["el"], encoding="unicode"), _FLAG_CONFIG)
                    done["config"] = True
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        if not (done["live"] or done["config"]):
            raise VirtError("That device isn't assigned to this machine")
        self._cache = (0.0, [], None)
        return done
