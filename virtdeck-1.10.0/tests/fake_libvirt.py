"""A tiny in-memory stand-in for the `libvirt` module, just enough to exercise VirtDeck's
media and USB logic without a hypervisor. It models the libvirt behaviours that matter here:

* a running domain has a *live* XML; a defined one has a separate *saved* XML
  (a transient domain has only the live one, and asks for it with either flag)
* updateDeviceFlags / attachDeviceFlags / detachDeviceFlags honour LIVE / CONFIG / FORCE
* a locked CD tray refuses a plain eject but gives way to FORCE
* USB hostdevs resolve to a concrete bus/device in the live XML, refuse devices held by
  another running domain and refuse ambiguous vendor:product matches
* network interfaces are identified by MAC; like QEMU, a *running* NIC accepts a new link
  state or a new network/bridge of the same type, but refuses model/type changes; hot-plug
  needs a free PCIe slot (``hotplug_slots``)
"""
from __future__ import annotations

import sys
import threading
import time
import types
import xml.etree.ElementTree as ET

mod = types.ModuleType("libvirt")


class libvirtError(Exception):
    pass


consts = dict(
    VIR_DOMAIN_NOSTATE=0, VIR_DOMAIN_RUNNING=1, VIR_DOMAIN_BLOCKED=2, VIR_DOMAIN_PAUSED=3,
    VIR_DOMAIN_SHUTDOWN=4, VIR_DOMAIN_SHUTOFF=5, VIR_DOMAIN_CRASHED=6, VIR_DOMAIN_PMSUSPENDED=7,
    VIR_DOMAIN_AFFECT_LIVE=1, VIR_DOMAIN_AFFECT_CONFIG=2, VIR_DOMAIN_DEVICE_MODIFY_FORCE=4,
    VIR_DOMAIN_XML_SECURE=1, VIR_DOMAIN_XML_INACTIVE=2,
    VIR_DOMAIN_METADATA_ELEMENT=2, VIR_DOMAIN_MEM_MAXIMUM=4, VIR_DOMAIN_VCPU_MAXIMUM=4,
    VIR_DOMAIN_EVENT_ID_LIFECYCLE=0, VIR_DOMAIN_EVENT_ID_REBOOT=1,
    VIR_DOMAIN_EVENT_STARTED=2, VIR_DOMAIN_EVENT_STOPPED=5,
    VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_AGENT=1, VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_LEASE=0,
    VIR_DOMAIN_REBOOT_GUEST_AGENT=2, VIR_DOMAIN_REBOOT_ACPI_POWER_BTN=1,
    VIR_DOMAIN_SHUTDOWN_GUEST_AGENT=2, VIR_DOMAIN_SHUTDOWN_ACPI_POWER_BTN=1,
    VIR_DOMAIN_SNAPSHOT_DELETE_METADATA_ONLY=1, VIR_KEYCODE_SET_LINUX=0,
    VIR_NODE_CPU_STATS_ALL_CPUS=-1, VIR_NODE_MEMORY_STATS_ALL_CELLS=-1,
    VIR_CONNECT_LIST_NODE_DEVICES_CAP_USB_DEV=1 << 4,
)
for k, v in consts.items():
    setattr(mod, k, v)
mod.libvirtError = libvirtError
for n in ("virConnect", "virDomain", "virNetwork", "virStoragePool", "virStream"):
    setattr(mod, n, type(n, (), {}))
mod.registerErrorHandler = lambda *a: None
mod.virEventRegisterDefaultImpl = lambda: 0
mod.virEventRunDefaultImpl = lambda: time.sleep(3600)

LIVE, CONFIG, FORCE = 1, 2, 4


class NodeDev:
    def __init__(self, xml):
        self._xml = xml

    def XMLDesc(self, _f=0):
        return self._xml


def usb_nodedev(bus, dev, vid, pid, vendor="", product="", extra=""):
    return NodeDev(
        f"<device><name>usb_{bus}_{dev}</name><path>/sys/devices/pci0000:00/usb{bus}/{bus}-{dev}</path>"
        f"<parent>usb_usb{bus}</parent><driver><name>usb</name></driver>"
        f"<capability type='usb_device'><bus>{bus}</bus><device>{dev}</device>"
        f"<product id='0x{pid:04x}'>{product}</product><vendor id='0x{vid:04x}'>{vendor}</vendor>{extra}"
        f"</capability></device>")


class Domain:
    def __init__(self, conn, name, xml, active=False, persistent=True, locked_trays=()):
        self.conn, self._name = conn, name
        self.uuid = f"00000000-0000-0000-0000-{abs(hash(name)) % 10**12:012d}"
        root = ET.fromstring(xml)
        self.cfg = root if persistent else None
        self.live = ET.fromstring(xml) if active else None
        self.persistent = persistent
        self.locked = set(locked_trays)  # target devs whose tray the guest has locked
        self.meta: dict[str, str] = {}
        self.hotplug_slots = 4  # free PCIe slots in the running guest

    # --- identity / state
    def name(self): return self._name
    def UUIDString(self): return self.uuid
    def isActive(self): return 1 if self.live is not None else 0
    def isPersistent(self): return 1 if self.persistent else 0
    def state(self): return (1 if self.live is not None else 5, 1)
    def info(self): return [1, 1048576, 1048576, 2, 0]
    def autostart(self): return 0
    def snapshotNum(self): return 0
    def interfaceAddresses(self, _s): return {}

    def XMLDesc(self, flags=0):
        if flags & consts["VIR_DOMAIN_XML_INACTIVE"]:
            root = self.cfg if self.cfg is not None else self.live  # transient: only the live def
        else:
            root = self.live if self.live is not None else self.cfg
        return ET.tostring(root, encoding="unicode")

    # --- metadata (power settings)
    def metadata(self, _t, _uri, _f):
        if "settings" not in self.meta:
            raise libvirtError("metadata not found")
        return self.meta["settings"]

    def setMetadata(self, _t, xml, _key, _uri, flags):
        if flags & CONFIG and not self.persistent:
            raise libvirtError("cannot set metadata on a transient domain")
        self.meta["settings"] = xml

    # --- helpers
    def _roots(self, flags):
        out = []
        if flags & LIVE:
            if self.live is None:
                raise libvirtError("Requested operation is not valid: domain is not running")
            out.append(("live", self.live))
        if flags & CONFIG:
            if not self.persistent:
                raise libvirtError("Requested operation is not valid: cannot change config of a transient domain")
            out.append(("config", self.cfg))
        if not out:  # no flags: libvirt uses the domain's current state
            out.append(("live", self.live) if self.live is not None else ("config", self.cfg))
        return out

    # --- device updates
    def updateDeviceFlags(self, xml, flags=0):
        new = ET.fromstring(xml)
        if new.tag == "interface":
            return self._nic_update(new, flags)
        if new.tag != "disk":
            raise libvirtError("unsupported device")
        tgt = new.find("target").get("dev")
        for which, root in self._roots(flags):
            devs = root.find("devices")
            for i, d in enumerate(list(devs)):
                if d.tag == "disk" and d.get("device") == "cdrom" and d.find("target").get("dev") == tgt:
                    ejecting = new.find("source") is None
                    if which == "live" and ejecting and tgt in self.locked and not flags & FORCE:
                        raise libvirtError(f"internal error: unable to execute QEMU command 'eject': "
                                           f"Device '{tgt}' is locked")
                    devs[i] = ET.fromstring(xml)
                    if which == "live" and ejecting:
                        self.locked.discard(tgt)
                    break
            else:
                raise libvirtError(f"no CD-ROM drive {tgt}")

    def attachDeviceFlags(self, xml, flags=0):
        new = ET.fromstring(xml)
        if new.tag == "interface":
            return self._nic_attach(new, flags)
        if new.tag != "hostdev":
            raise libvirtError("unsupported device")
        for which, root in self._roots(flags):
            devs = root.find("devices")
            src = new.find("source")
            vid = int(src.find("vendor").get("id"), 16)
            pid = int(src.find("product").get("id"), 16)
            if which == "config":
                devs.append(ET.fromstring(xml))
                continue
            addr = src.find("address")
            cands = [n for n in self.conn.usb_devices
                     if (vid, pid) == n.ids and (addr is None or (int(addr.get("bus")), int(addr.get("device"))) == n.addr)]
            if not cands:
                raise libvirtError(f"Requested operation is not valid: USB device {vid:04x}:{pid:04x} not found")
            if len(cands) > 1:
                raise libvirtError(f"Multiple USB devices for {vid:04x}:{pid:04x}, use <address> to specify one")
            n = cands[0]
            for other in self.conn.domains:
                if other is not self and other.live is not None:
                    for h in other.live.findall("./devices/hostdev[@type='usb']"):
                        a = h.find("source/address")
                        if (int(a.get("bus")), int(a.get("device"))) == n.addr:
                            raise libvirtError(f"Requested operation is not valid: USB device {vid:04x}:{pid:04x} "
                                               f"is in use by driver QEMU, domain {other.name()}")
            resolved = ET.fromstring(xml)
            s = resolved.find("source")
            for old in s.findall("address"):
                s.remove(old)
            ET.SubElement(s, "address", {"bus": str(n.addr[0]), "device": str(n.addr[1])})
            ET.SubElement(resolved, "address", {"type": "usb", "bus": "0", "port": "1"})
            devs.append(resolved)

    def detachDeviceFlags(self, xml, flags=0):
        want = ET.fromstring(xml)
        if want.tag == "interface":
            return self._nic_detach(want, flags)
        ws = want.find("source")
        for which, root in self._roots(flags):
            devs = root.find("devices")
            for d in list(devs.findall("hostdev")):
                s = d.find("source")
                same_ids = (s.find("vendor").get("id"), s.find("product").get("id")) == (
                    ws.find("vendor").get("id"), ws.find("product").get("id"))
                wa, da = ws.find("address"), s.find("address")
                same_addr = wa is None or da is None or dict(wa.attrib) == dict(da.attrib)
                if same_ids and same_addr:
                    devs.remove(d)
                    break
            else:
                raise libvirtError("device not found: no matching hostdev")


def _mac(el):
    m = el.find("mac")
    return m.get("address").lower() if m is not None else None


def _nic_view(el):
    src = el.find("source")
    model = el.find("model")
    link = el.find("link")
    return {"type": el.get("type"), "model": model.get("type") if model is not None else None,
            "link": link.get("state") if link is not None else "up",
            "source": dict(src.attrib) if src is not None else {}}


def _nic_update(self, new, flags):
    mac = _mac(new)
    for which, root in self._roots(flags):
        devs = root.find("devices")
        for i, d in enumerate(list(devs)):
            if d.tag == "interface" and _mac(d) == mac:
                if which == "live":
                    a, b = _nic_view(d), _nic_view(new)
                    if a["type"] != b["type"]:
                        raise libvirtError("Operation not supported: unable to change config on 'network' "
                                           "network type")
                    if a["model"] != b["model"]:
                        raise libvirtError("Operation not supported: cannot modify network device model")
                    if b["type"] == "network" and b["source"].get("network") not in self.conn.networks:
                        raise libvirtError(f"Network not found: no network with matching name "
                                           f"'{b['source'].get('network')}'")
                devs[i] = new
                break
        else:
            raise libvirtError(f"device not found: no device matching MAC address {mac} found")


def _nic_attach(self, new, flags):
    mac = _mac(new)
    for which, root in self._roots(flags):
        devs = root.find("devices")
        if any(_mac(d) == mac for d in devs.findall("interface")):
            raise libvirtError(f"operation failed: target {mac} already exists")
        if which == "live":
            if self.hotplug_slots <= 0:
                raise libvirtError("internal error: No more available PCI slots")
            self.hotplug_slots -= 1
        devs.append(ET.fromstring(ET.tostring(new)))


def _nic_detach(self, want, flags):
    mac = _mac(want)
    for _which, root in self._roots(flags):
        devs = root.find("devices")
        for d in devs.findall("interface"):
            if _mac(d) == mac:
                devs.remove(d)
                break
        else:
            raise libvirtError(f"device not found: no device matching MAC address {mac} found")


Domain._nic_update, Domain._nic_attach, Domain._nic_detach = _nic_update, _nic_attach, _nic_detach


class Conn:
    def __init__(self):
        self.domains: list[Domain] = []
        self.usb_devices: list[Usb] = []
        self.callbacks: dict[int, list] = {}
        self.nodedevs: list[NodeDev] = []
        self.networks: set[str] = {"default"}

    def isAlive(self): return 1
    def listAllNetworks(self, _f=0): return []
    def setKeepAlive(self, *a): pass
    def domainEventRegisterAny(self, _d, ev, cb, _o): self.callbacks.setdefault(ev, []).append(cb)
    def listAllDomains(self, _f=0): return list(self.domains)

    def lookupByUUIDString(self, u):
        for d in self.domains:
            if d.uuid == u:
                return d
        raise libvirtError("Domain not found")

    def lookupByName(self, n):
        for d in self.domains:
            if d.name() == n:
                return d
        raise libvirtError("Domain not found")

    def storageVolLookupByPath(self, p): raise libvirtError("no such volume")
    def listAllDevices(self, _f=0): return list(self.nodedevs)

    def defineXML(self, xml):
        root = ET.fromstring(xml)
        d = Domain(self, root.findtext("name"), xml, active=False)
        self.domains.append(d)
        return d

    def fire(self, ev, dom, *args):
        for cb in self.callbacks.get(ev, []):
            cb(self, dom, *args, None)


class Usb:
    def __init__(self, bus, dev, vid, pid):
        self.addr, self.ids = (bus, dev), (vid, pid)


_conn = Conn()
mod.open = lambda uri: _conn
sys.modules["libvirt"] = mod


def reset() -> Conn:
    global _conn
    _conn = Conn()
    mod.open = lambda uri: _conn
    return _conn


def add_usb(conn, bus, dev, vid, pid, vendor="", product="", extra=""):
    conn.usb_devices.append(Usb(bus, dev, vid, pid))
    conn.nodedevs.append(usb_nodedev(bus, dev, vid, pid, vendor, product, extra))


def vm_xml(name, isos=(), usb_model="qemu-xhci", extra=""):
    """isos: [(target, path or None)] CD drives."""
    cds = ""
    for t, p in isos:
        src = f"<source file='{p}'/>" if p else ""
        cds += (f"<disk type='file' device='cdrom'><driver name='qemu' type='raw'/>{src}"
                f"<target dev='{t}' bus='sata'/><readonly/></disk>")
    ctrl = f"<controller type='usb' model='{usb_model}'/>" if usb_model else ""
    return (f"<domain type='kvm'><name>{name}</name><devices>{cds}{ctrl}{extra}</devices></domain>")
