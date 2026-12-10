"""Network interfaces of a machine: list, add, change and remove them after creation.

Changes go to the running guest, the saved configuration or both (same `scope`
semantics as media and USB, see common.resolve_scope). What QEMU can change on a
running guest is limited:

  live-changeable   link state (cable plugged/unplugged), the virtual network or
                    host bridge it is connected to (same interface type)
  next start only   model, MAC address, virtio queue count, switching between
                    network / bridge / direct (macvtap)

so an "apply now" request that includes the second kind is saved for the next start
and reported back as such, instead of failing or being silently dropped.
"""
from __future__ import annotations

import random
import re
import time
import xml.etree.ElementTree as ET

import libvirt

from . import hostnet
from .common import VirtError, resolve_scope

TYPES = ("network", "bridge", "direct")
MODELS = ("virtio", "e1000e", "e1000", "rtl8139", "vmxnet3")
DIRECT_MODES = ("bridge", "vepa", "private", "passthrough")
MAC_RE = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:@-]{0,62}$")
LIVE_FLAG = libvirt.VIR_DOMAIN_AFFECT_LIVE
CONFIG_FLAG = libvirt.VIR_DOMAIN_AFFECT_CONFIG
SPARE_ROOT_PORTS = 4  # free PCIe slots so NICs (and disks) can be hot-plugged into q35 guests


def parse_nics(root: ET.Element) -> list[dict]:
    out = []
    for el in root.findall("./devices/interface"):
        src = el.find("source")
        mac = el.find("mac")
        model = el.find("model")
        link = el.find("link")
        drv = el.find("driver")
        tgt = el.find("target")
        typ = el.get("type")
        source = None
        if src is not None:
            source = src.get("network") or src.get("bridge") or src.get("dev")
        q = drv.get("queues") if drv is not None else None
        out.append({
            "type": typ,
            "source": source,
            "mode": src.get("mode") if (src is not None and typ == "direct") else None,
            "mac": (mac.get("address") or "").lower() if mac is not None else None,
            "model": model.get("type") if model is not None else None,
            "link": "down" if (link is not None and link.get("state") == "down") else "up",
            "queues": int(q) if q and q.isdigit() else None,
            "target": tgt.get("dev") if tgt is not None else None,
            "editable": typ in TYPES,
            "el": el,
        })
    return out


def random_mac(taken: set[str]) -> str:
    while True:
        mac = "52:54:00:%02x:%02x:%02x" % (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
        if mac not in taken:
            return mac


def normalize(spec: dict, vcpus: int | None = None) -> dict:
    """Validate a NIC description from the UI."""
    typ = spec.get("type") or "network"
    if typ not in TYPES:
        raise VirtError("Connection must be a virtual network, a host bridge or a direct (macvtap) link")
    source = str(spec.get("source") or "").strip()
    if not source:
        raise VirtError({"network": "Pick a virtual network", "bridge": "Pick a host bridge",
                         "direct": "Pick a host interface"}[typ])
    if not NAME_RE.match(source):
        raise VirtError(f"Invalid name: {source}")
    model = spec.get("model") or "virtio"
    if model not in MODELS:
        raise VirtError(f"Unknown NIC model '{model}'")
    out = {"type": typ, "source": source, "model": model, "link": "down" if spec.get("link") == "down" else "up"}
    if typ == "direct":
        mode = spec.get("mode") or "bridge"
        if mode not in DIRECT_MODES:
            raise VirtError(f"Unknown macvtap mode '{mode}'")
        out["mode"] = mode
    mac = str(spec.get("mac") or "").strip().lower()
    if mac:
        if not MAC_RE.match(mac):
            raise VirtError("MAC address must look like 52:54:00:12:34:56")
        if int(mac[:2], 16) & 1:
            raise VirtError("That is a multicast MAC address; the first byte must be even (e.g. 52:54:00:…)")
        out["mac"] = mac
    q = spec.get("queues")
    if q not in (None, "", 0, "0", 1, "1"):
        try:
            q = int(q)
        except (TypeError, ValueError) as e:
            raise VirtError("Queues must be a number") from e
        if model != "virtio":
            raise VirtError("Multiple queues need the virtio model")
        if not 2 <= q <= 64 or (vcpus and q > max(vcpus, 1)):
            raise VirtError(f"Queues must be between 2 and the number of vCPUs ({vcpus})")
        out["queues"] = q
    return out


def nic_xml(n: dict, keep: ET.Element | None = None) -> str:
    """XML for one interface. `keep` = existing element whose PCI address/alias/target
    are preserved, so the guest keeps the same slot (and the same NIC name inside)."""
    el = ET.Element("interface", {"type": n["type"]})
    ET.SubElement(el, "mac", {"address": n["mac"]})
    attrs = {"network": n["source"]} if n["type"] == "network" else (
        {"bridge": n["source"]} if n["type"] == "bridge" else {"dev": n["source"], "mode": n.get("mode", "bridge")})
    ET.SubElement(el, "source", attrs)
    ET.SubElement(el, "model", {"type": n["model"]})
    if n.get("queues"):
        ET.SubElement(el, "driver", {"name": "vhost", "queues": str(n["queues"])})
    if n.get("link") == "down":
        ET.SubElement(el, "link", {"state": "down"})
    if keep is not None:
        for tag in ("target", "alias", "address", "rom", "boot"):
            for x in keep.findall(tag):
                if tag == "target" and n["type"] != keep.get("type"):
                    continue
                el.append(x)
    return ET.tostring(el, encoding="unicode")


def _slot(el: ET.Element) -> tuple | None:
    a = el.find("address")
    if a is None or a.get("type") != "pci":
        return None
    return tuple(int(a.get(k, "0"), 16) for k in ("domain", "bus", "slot", "function"))


def _public(n: dict) -> dict:
    return {k: v for k, v in n.items() if k != "el"}


class NicOps:
    def __init__(self, virt):
        self.virt = virt
        self._rates: dict[str, tuple[float, int, int]] = {}

    # ------------------------------------------------------------- reading
    def domain_nics(self, d: libvirt.virDomain) -> list[dict]:
        """NICs merged across the running guest and the saved configuration (by MAC)."""
        v = self.virt
        active, persistent = bool(d.isActive()), bool(d.isPersistent())
        live = {n["mac"]: n for n in parse_nics(v._parse_xml(d))} if active else {}
        cfg = {n["mac"]: n for n in parse_nics(v._parse_xml(d, inactive=True))} if persistent else {}
        # A MAC change in the saved config shows up as a live-only and a config-only NIC in the
        # same PCI slot: that's one NIC whose MAC changes at the next start.
        renamed = {}
        cfg_slots = {_slot(n["el"]): m for m, n in cfg.items() if m not in live and _slot(n["el"])}
        for m, n in live.items():
            if m not in cfg and _slot(n["el"]) in cfg_slots:
                renamed[m] = cfg_slots.pop(_slot(n["el"]))
        out = []
        for old, newmac in renamed.items():
            a, b = live[old], cfg[newmac]
            row = _public(a)
            row["in_live"] = row["in_config"] = True
            row["pending"] = {k: b[k] for k in ("type", "source", "mode", "model", "link", "queues") if a[k] != b[k]}
            row["pending"]["mac"] = newmac
            out.append(row)
        skip = set(renamed) | set(renamed.values())
        for mac in [m for m in live if m not in skip] + [m for m in cfg if m not in live and m not in skip]:
            cur = live.get(mac) or cfg.get(mac)
            row = _public(cur)
            row["in_live"], row["in_config"] = mac in live, mac in cfg
            if mac in live and mac in cfg:
                a, b = live[mac], cfg[mac]
                diff = [k for k in ("type", "source", "mode", "model", "link", "queues") if a[k] != b[k]]
                row["pending"] = {k: b[k] for k in diff}  # what the saved config will change at next start
            else:
                row["pending"] = {}
            out.append(row)
        return out

    def sources(self) -> dict:
        """Everything a NIC can be connected to."""
        v = self.virt
        nets = []
        for n in v.conn.listAllNetworks():
            try:
                root = ET.fromstring(n.XMLDesc(0))
            except libvirt.libvirtError:
                continue
            fwd = root.find("forward")
            nets.append({"name": n.name(), "active": bool(n.isActive()),
                         "mode": fwd.get("mode", "nat") if fwd is not None else "isolated"})
        bridges, devices = [], []
        try:
            links = hostnet.read_state()["links"]
        except hostnet.NetError:
            links = []
        for l in links:
            if l["protected"] or l["name"].startswith("veth"):
                continue
            if l["kind"] == "bridge":
                bridges.append({"name": l["name"], "carrier": l["carrier"],
                                "addresses": [a["address"] for a in l["addresses"] if a["family"] == "inet"]})
            elif l["kind"] in ("ethernet", "bond", "vlan", "veth", "dummy") and not l.get("master"):
                devices.append({"name": l["name"], "kind": l["kind"], "driver": l.get("driver"),
                                "speed": l.get("speed"), "carrier": l["carrier"]})
        return {"networks": sorted(nets, key=lambda x: x["name"]), "bridges": bridges, "devices": devices,
                "models": list(MODELS), "modes": list(DIRECT_MODES)}

    def _taken_macs(self) -> set[str]:
        taken = set()
        for d in self.virt.conn.listAllDomains():
            for inactive in (False, True):
                try:
                    taken.update(n["mac"] for n in parse_nics(self.virt._parse_xml(d, inactive=inactive)) if n["mac"])
                except libvirt.libvirtError:
                    pass
        return taken

    # ------------------------------------------------------------- changes
    def add(self, ident: str, spec: dict, scope: str = "auto") -> dict:
        v = self.virt
        d = v.dom(ident)
        n = normalize(spec, d.info()[3])
        taken = self._taken_macs()
        if "mac" not in n:
            n["mac"] = random_mac(taken)
        elif n["mac"] in taken:
            raise VirtError(f"MAC {n['mac']} is already used by a machine on this host")
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        xml = nic_xml(n)
        done, notes = {"live": False, "config": False}, []
        if config:
            try:
                d.attachDeviceFlags(xml, CONFIG_FLAG)
                done["config"] = True
            except libvirt.libvirtError as e:
                raise VirtError(f"Couldn't add the interface: {e}") from e
        if live:
            try:
                d.attachDeviceFlags(xml, LIVE_FLAG)
                done["live"] = True
            except libvirt.libvirtError as e:
                msg = str(e)
                if not done["config"]:
                    raise VirtError(f"Couldn't hot-plug the interface: {msg}") from e
                if "slot" in msg.lower() or "pci" in msg.lower():
                    added = self._add_spare_ports(d)
                    notes.append("The running machine has no free PCIe hot-plug slot, so the interface appears "
                                 "after the next restart." + (" Spare slots were added for next time." if added else ""))
                else:
                    notes.append(f"Saved, but couldn't hot-plug it into the running machine ({msg}); "
                                 "it appears after the next restart.")
        return {**done, "mac": n["mac"], "notes": notes}

    def update(self, ident: str, mac: str, spec: dict, scope: str = "auto") -> dict:
        v = self.virt
        d = v.dom(ident)
        mac = (mac or "").lower()
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        new = normalize({**spec, "mac": spec.get("mac") or mac}, d.info()[3])
        partner = self._find_cfg(d, mac) if d.isPersistent() else None
        own = {mac} | ({partner["mac"]} if partner else set())
        if new["mac"] not in own and new["mac"] in self._taken_macs():
            raise VirtError(f"MAC {new['mac']} is already used by a machine on this host")
        done, notes = {"live": False, "config": False}, []

        if config:
            cur = self._find_cfg(d, mac)
            if cur is None:
                if not live:
                    raise VirtError("This interface isn't in the saved configuration")
            else:
                try:
                    if new["mac"] != cur["mac"]:
                        # The MAC identifies the device: replace it, keeping its PCI slot.
                        d.detachDeviceFlags(ET.tostring(cur["el"], encoding="unicode"), CONFIG_FLAG)
                        d.attachDeviceFlags(nic_xml(new, keep=cur["el"]), CONFIG_FLAG)
                    else:
                        d.updateDeviceFlags(nic_xml(new, keep=cur["el"]), CONFIG_FLAG)
                    done["config"] = True
                except libvirt.libvirtError as e:
                    raise VirtError(f"Couldn't save the change: {e}") from e

        if live:
            cur = self._find(parse_nics(v._parse_xml(d)), mac)
            if cur is None:
                notes.append("This interface isn't in the running machine; the change applies after a restart.")
            else:
                changed = {k for k in ("type", "source", "mode", "model", "link", "queues")
                           if (cur.get(k) or None) != (new.get(k) or None)} | ({"mac"} if new["mac"] != mac else set())
                # QEMU can re-plug a running NIC into another network/bridge of the *same* type;
                # anything that changes what kind of device it is waits for the next start.
                hot = {"link", "source"} if ("type" not in changed and cur["type"] in ("network", "bridge")) else {"link"}
                cold = changed - hot
                if changed - cold:
                    partial = dict(cur)
                    for k in changed - cold:
                        partial[k] = new[k]
                    try:
                        d.updateDeviceFlags(nic_xml(partial, keep=cur["el"]), LIVE_FLAG)
                        done["live"] = True
                    except libvirt.libvirtError as e:
                        if not done["config"]:
                            raise VirtError(f"Couldn't change the running interface: {e}") from e
                        notes.append(f"Saved, but couldn't apply it to the running machine ({e}).")
                if cold:
                    words = {"model": "model", "mac": "MAC address", "queues": "queue count", "type": "connection type",
                             "mode": "macvtap mode", "source": "connection"}
                    items = sorted(words[k] for k in cold)
                    what = items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
                    what = what[0].upper() + what[1:]
                    notes.append(f"{what} can't change while the machine is running: "
                                 + ("saved, takes effect after the next restart." if done["config"]
                                    else "save it to the configuration and restart the machine."))
        return {**done, "mac": new["mac"], "notes": notes}

    def remove(self, ident: str, mac: str, scope: str = "auto") -> dict:
        v = self.virt
        d = v.dom(ident)
        mac = (mac or "").lower()
        live, config = resolve_scope(scope, bool(d.isActive()), bool(d.isPersistent()))
        done, notes = {"live": False, "config": False}, []
        if config:
            cur = self._find_cfg(d, mac)
            if cur is not None:
                try:
                    d.detachDeviceFlags(ET.tostring(cur["el"], encoding="unicode"), CONFIG_FLAG)
                    done["config"] = True
                except libvirt.libvirtError as e:
                    raise VirtError(f"Couldn't remove it from the configuration: {e}") from e
        if live:
            cur = self._find(parse_nics(v._parse_xml(d)), mac)
            if cur is not None:
                try:
                    d.detachDeviceFlags(ET.tostring(cur["el"], encoding="unicode"), LIVE_FLAG)
                except libvirt.libvirtError as e:
                    if not done["config"]:
                        raise VirtError(f"Couldn't unplug the interface: {e}") from e
                    notes.append(f"Removed from the configuration; unplugging it now failed ({e}).")
                else:
                    # PCIe unplug is asynchronous: the guest has to release the device.
                    for _ in range(10):
                        if self._find(parse_nics(v._parse_xml(d)), mac) is None:
                            done["live"] = True
                            break
                        time.sleep(0.3)
                    else:
                        notes.append("Unplug requested — the guest hasn't released the interface yet. "
                                     "It needs PCIe hot-plug support; otherwise it's gone after the next restart.")
        if not (done["live"] or done["config"] or notes):
            raise VirtError("No interface with that MAC address")
        return {**done, "notes": notes}

    # ------------------------------------------------------------- helpers
    @staticmethod
    def _find(nics: list[dict], mac: str) -> dict | None:
        return next((n for n in nics if n["mac"] == mac), None)

    def _find_cfg(self, d: libvirt.virDomain, mac: str) -> dict | None:
        """The saved-config NIC for `mac`, also when its MAC was changed there (same PCI slot)."""
        cfg = parse_nics(self.virt._parse_xml(d, inactive=True))
        hit = self._find(cfg, mac)
        if hit is not None or not d.isActive():
            return hit
        cur = self._find(parse_nics(self.virt._parse_xml(d)), mac)
        if cur is None or _slot(cur["el"]) is None:
            return None
        live_macs = {n["mac"] for n in parse_nics(self.virt._parse_xml(d))}
        return next((n for n in cfg if _slot(n["el"]) == _slot(cur["el"]) and n["mac"] not in live_macs), None)

    def _add_spare_ports(self, d: libvirt.virDomain) -> bool:
        """Give a q35 machine spare PCIe root ports in its saved config (used from next start)."""
        try:
            root = ET.fromstring(d.XMLDesc(libvirt.VIR_DOMAIN_XML_INACTIVE))
            ot = root.find("./os/type")
            if ot is None or "q35" not in (ot.get("machine") or ""):
                return False
            devs = root.find("devices")
            pci = devs.findall("controller[@type='pci']")
            if not any(c.get("model") == "pcie-root" for c in pci):
                ET.SubElement(devs, "controller", {"type": "pci", "index": "0", "model": "pcie-root"})
            nxt = max((int(c.get("index", "0")) for c in pci), default=0) + 1
            for i in range(nxt, nxt + SPARE_ROOT_PORTS):
                ET.SubElement(devs, "controller", {"type": "pci", "index": str(i), "model": "pcie-root-port"})
            self.virt.conn.defineXML(ET.tostring(root, encoding="unicode"))
            return True
        except (libvirt.libvirtError, ET.ParseError):
            return False

    # ------------------------------------------------------------ host side
    def host_nics(self) -> list[dict]:
        """Host network interfaces with live traffic rates, for the Overview."""
        try:
            links = hostnet.read_state()["links"]
        except hostnet.NetError as e:
            raise VirtError(str(e)) from e
        try:
            lv_bridges = {n["bridge"]: n["name"] for n in self.virt.networks() if n.get("bridge")}
        except VirtError:
            lv_bridges = {}
        now = time.monotonic()
        out = []
        for l in links:
            name, kind = l["name"], l["kind"]
            if kind not in ("ethernet", "wireless", "bond", "bridge", "vlan", "veth") or name.startswith("veth"):
                continue
            if l["protected"] and name not in lv_bridges:
                continue
            rx, tx = _stat(name, "rx_bytes"), _stat(name, "tx_bytes")
            prev = self._rates.get(name)
            self._rates[name] = (now, rx, tx)
            rx_rate = tx_rate = None
            if prev and now > prev[0] and rx >= prev[1] and tx >= prev[2]:
                dt = now - prev[0]
                rx_rate, tx_rate = (rx - prev[1]) / dt, (tx - prev[2]) / dt
            out.append({
                "name": name, "kind": kind, "driver": l.get("driver"), "speed": l.get("speed"),
                "up": l["up"], "carrier": l["carrier"], "mac": l.get("mac"), "mtu": l.get("mtu"),
                "master": l.get("master"), "libvirt_network": lv_bridges.get(name),
                "addresses": [a["address"] for a in l["addresses"] if not a["address"].startswith("fe80")],
                "rx_bytes": rx, "tx_bytes": tx, "rx_rate": rx_rate, "tx_rate": tx_rate,
            })
        order = {"ethernet": 0, "wireless": 0, "veth": 0, "bond": 1, "vlan": 2, "bridge": 3}
        out.sort(key=lambda x: (order.get(x["kind"], 9), x["name"]))
        return out


def _stat(iface: str, key: str) -> int:
    try:
        with open(f"/sys/class/net/{iface}/statistics/{key}") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0

