"""Host network model: read live state, validate desired config, plan `ip` commands.

Pure logic — nothing here changes the system. `netd.py` (root) executes the plans.

Config document (stored in /etc/virtdeck/network.json):
{
  "interfaces": [
    {"name": "bond0", "type": "bond", "members": ["eth0", "eth1"], "mode": "802.3ad",
     "miimon": 100, "lacp_rate": "fast", "xmit_hash_policy": "layer3+4"},
    {"name": "br0", "type": "bridge", "members": ["bond0"], "stp": false, "inherit_mac": true,
     "ipv4": {"method": "static", "addresses": ["192.168.1.10/24"], "gateway": "192.168.1.1"},
     "dns": ["1.1.1.1"]},
    {"name": "br0.30", "type": "vlan", "parent": "br0", "vlan_id": 30},
    {"name": "eth2", "type": "ethernet", "mtu": 9000, "ipv4": {"method": "dhcp"}}
  ]
}
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import shutil
import subprocess

IP = shutil.which("ip") or "/sbin/ip"

TYPES = ("bridge", "bond", "vlan", "ethernet")
VIRTUAL = ("bridge", "bond", "vlan")
BOND_MODES = ("balance-rr", "active-backup", "balance-xor", "broadcast", "802.3ad", "balance-tlb", "balance-alb")
HASH_POLICIES = ("layer2", "layer2+3", "layer3+4", "encap2+3", "encap3+4")
HASH_MODES = ("balance-xor", "802.3ad", "balance-tlb", "balance-alb")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,14}$")
PROTECTED_PREFIXES = ("lo", "virbr", "vnet", "macvtap", "docker", "br-", "cni", "flannel", "tailscale", "wg", "zt")
MEMBER_KINDS = ("ethernet", "veth", "dummy")  # leaf devices that can be enslaved


class NetError(Exception):
    pass


# ----------------------------------------------------------------- reading
def _ipj(*args: str) -> list:
    try:
        out = subprocess.run([IP, "-j", *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise NetError(f"cannot run ip: {e}") from e
    if out.returncode != 0:
        raise NetError(out.stderr.strip() or f"ip {' '.join(args)} failed")
    return json.loads(out.stdout or "[]")


def _sys(iface: str, attr: str) -> str | None:
    try:
        with open(f"/sys/class/net/{iface}/{attr}") as f:
            return f.read().strip()
    except OSError:
        return None


def is_protected(name: str) -> bool:
    return name == "lo" or name.startswith(PROTECTED_PREFIXES[1:])


def read_state() -> dict:
    """Snapshot of every link with addresses and default routes (works unprivileged)."""
    links = _ipj("-d", "link", "show")
    addrs = {a["ifname"]: a.get("addr_info", []) for a in _ipj("addr", "show")}
    routes = []
    for fam in ("-4", "-6"):
        try:
            for r in _ipj(fam, "route", "show", "default"):
                routes.append({"family": "inet6" if fam == "-6" else "inet", "dst": r.get("dst"),
                               "gateway": r.get("gateway"), "dev": r.get("dev"), "metric": r.get("metric"),
                               "protocol": r.get("protocol")})
        except NetError:
            pass
    out = []
    for l in links:
        name = l["ifname"]
        li = l.get("linkinfo") or {}
        kind = li.get("info_kind")
        if not kind:
            if l.get("link_type") == "loopback":
                kind = "loopback"
            elif os.path.isdir(f"/sys/class/net/{name}/wireless"):
                kind = "wireless"
            elif l.get("link_type") == "ether":
                kind = "ethernet"
            else:
                kind = l.get("link_type") or "other"
        data = li.get("info_data") or {}
        flags = l.get("flags") or []
        speed = _sys(name, "speed")
        drv = None
        try:
            drv = os.path.basename(os.readlink(f"/sys/class/net/{name}/device/driver"))
        except OSError:
            pass
        item = {
            "name": name,
            "kind": kind,
            "slave_kind": li.get("info_slave_kind"),
            "master": l.get("master"),
            "mac": l.get("address"),
            "perm_mac": l.get("permaddr") or l.get("address"),
            "mtu": l.get("mtu"),
            "up": "UP" in flags,
            "carrier": "LOWER_UP" in flags,
            "operstate": l.get("operstate"),
            "speed": int(speed) if speed and speed.lstrip("-").isdigit() and int(speed) > 0 else None,
            "driver": drv,
            "parent": l.get("link"),
            "protected": is_protected(name) or kind in ("loopback", "tun", "wireguard"),
            "addresses": [
                {"family": a.get("family"), "address": f"{a.get('local')}/{a.get('prefixlen')}",
                 "dynamic": bool(a.get("dynamic")) or a.get("valid_life_time", 4294967295) != 4294967295,
                 "scope": a.get("scope")}
                for a in addrs.get(name, []) if a.get("scope") in ("global", None)
            ],
        }
        if kind == "bond":
            item["bond"] = {"mode": data.get("mode"), "miimon": data.get("miimon"),
                            "lacp_rate": data.get("ad_lacp_rate"), "xmit_hash_policy": data.get("xmit_hash_policy")}
        elif kind == "bridge":
            item["bridge"] = {"stp": bool(data.get("stp_state")), "vlan_filtering": bool(data.get("vlan_filtering"))}
        elif kind == "vlan":
            item["vlan"] = {"id": data.get("id"), "protocol": data.get("protocol")}
        out.append(item)
    return {"links": out, "routes": routes}


# -------------------------------------------------------------- validation
def _addr(s: str, field: str) -> str:
    try:
        return str(ipaddress.ip_interface(s.strip()))
    except ValueError as e:
        raise NetError(f"{field}: invalid address '{s}' (use CIDR, e.g. 192.168.1.10/24)") from e


def _ip(s: str, field: str) -> str:
    try:
        return str(ipaddress.ip_address(s.strip()))
    except ValueError as e:
        raise NetError(f"{field}: invalid IP '{s}'") from e


def normalize(cfg: dict, live: dict, prev: dict | None = None) -> dict:
    """Validate and normalise a config document. Raises NetError with a readable message."""
    if not isinstance(cfg, dict) or not isinstance(cfg.get("interfaces", []), list):
        raise NetError("config must be an object with an 'interfaces' list")
    live_by = {l["name"]: l for l in live["links"]}
    prev_names = {i["name"] for i in (prev or {}).get("interfaces", [])}
    items = cfg.get("interfaces", [])
    if len(items) > 128:
        raise NetError("too many interfaces")
    out, names = [], set()
    for raw in items:
        if not isinstance(raw, dict):
            raise NetError("interface entries must be objects")
        name = str(raw.get("name", "")).strip()
        typ = raw.get("type")
        where = f"{name or '?'}"
        if not NAME_RE.match(name):
            raise NetError(f"{where}: invalid interface name (letters, digits, . _ -, max 15 chars)")
        if is_protected(name):
            raise NetError(f"{where}: this interface is managed by libvirt/the system and can't be configured here")
        if name in names:
            raise NetError(f"{where}: defined twice")
        names.add(name)
        if typ not in TYPES:
            raise NetError(f"{where}: unknown type '{typ}'")
        it: dict = {"name": name, "type": typ}
        lv = live_by.get(name)
        if typ == "ethernet":
            if not lv:
                raise NetError(f"{where}: no such interface on this host")
            if lv["kind"] not in MEMBER_KINDS + ("wireless",):
                raise NetError(f"{where}: is a {lv['kind']}, not a physical NIC")
        elif lv and name not in prev_names and lv["kind"] != typ:
            raise NetError(f"{where}: a {lv['kind']} interface with this name already exists")
        if typ in ("bridge", "bond"):
            mem = raw.get("members") or []
            if not isinstance(mem, list) or not all(isinstance(m, str) for m in mem):
                raise NetError(f"{where}: members must be a list of interface names")
            it["members"] = list(dict.fromkeys(m.strip() for m in mem if m.strip()))
            if typ == "bond" and not it["members"]:
                raise NetError(f"{where}: a bond needs at least one member")
        if typ == "bond":
            mode = raw.get("mode", "802.3ad")
            if mode not in BOND_MODES:
                raise NetError(f"{where}: invalid bond mode")
            it["mode"] = mode
            it["miimon"] = int(raw.get("miimon", 100))
            if not 0 <= it["miimon"] <= 10000:
                raise NetError(f"{where}: miimon must be 0–10000 ms")
            if mode == "802.3ad":
                it["lacp_rate"] = raw.get("lacp_rate", "slow")
                if it["lacp_rate"] not in ("slow", "fast"):
                    raise NetError(f"{where}: lacp_rate must be slow or fast")
            if mode in HASH_MODES:
                it["xmit_hash_policy"] = raw.get("xmit_hash_policy", "layer2")
                if it["xmit_hash_policy"] not in HASH_POLICIES:
                    raise NetError(f"{where}: invalid transmit hash policy")
            if mode == "active-backup" and raw.get("primary"):
                it["primary"] = str(raw["primary"])
                if it["primary"] not in it["members"]:
                    raise NetError(f"{where}: primary must be one of the members")
        if typ == "bridge":
            it["stp"] = bool(raw.get("stp", False))
            it["inherit_mac"] = bool(raw.get("inherit_mac", True))
            it["vlan_filtering"] = bool(raw.get("vlan_filtering", False))
        if typ == "vlan":
            it["parent"] = str(raw.get("parent", "")).strip()
            try:
                it["vlan_id"] = int(raw.get("vlan_id"))
            except (TypeError, ValueError) as e:
                raise NetError(f"{where}: VLAN ID required") from e
            if not 1 <= it["vlan_id"] <= 4094:
                raise NetError(f"{where}: VLAN ID must be 1–4094")
        if raw.get("mtu") not in (None, "", 0):
            it["mtu"] = int(raw["mtu"])
            if not 576 <= it["mtu"] <= 9216:
                raise NetError(f"{where}: MTU must be 576–9216")
        v4 = raw.get("ipv4") or {}
        m4 = v4.get("method", "none")
        if m4 not in ("none", "dhcp", "static"):
            raise NetError(f"{where}: IPv4 method must be none, dhcp or static")
        it["ipv4"] = {"method": m4}
        if m4 == "static":
            a = [_addr(x, f"{where} IPv4") for x in v4.get("addresses") or [] if str(x).strip()]
            if not a or any(ipaddress.ip_interface(x).version != 4 for x in a):
                raise NetError(f"{where}: static IPv4 needs at least one IPv4 address in CIDR form")
            it["ipv4"]["addresses"] = a
            if v4.get("gateway"):
                it["ipv4"]["gateway"] = _ip(v4["gateway"], f"{where} gateway")
        v6 = raw.get("ipv6") or {}
        m6 = v6.get("method", "none")
        if m6 not in ("none", "auto", "static"):
            raise NetError(f"{where}: IPv6 method must be none, auto or static")
        it["ipv6"] = {"method": m6}
        if m6 == "static":
            a = [_addr(x, f"{where} IPv6") for x in v6.get("addresses") or [] if str(x).strip()]
            if not a or any(ipaddress.ip_interface(x).version != 6 for x in a):
                raise NetError(f"{where}: static IPv6 needs at least one IPv6 address")
            it["ipv6"]["addresses"] = a
            if v6.get("gateway"):
                it["ipv6"]["gateway"] = _ip(v6["gateway"], f"{where} IPv6 gateway")
        dns = [_ip(x, f"{where} DNS") for x in raw.get("dns") or [] if str(x).strip()]
        if dns:
            it["dns"] = dns[:3]
        if raw.get("comment"):
            it["comment"] = str(raw["comment"])[:120]
        out.append(it)

    by = {i["name"]: i for i in out}
    owner: dict[str, str] = {}
    for it in out:
        for m in it.get("members", []):
            w = it["name"]
            if m == w:
                raise NetError(f"{w}: cannot be a member of itself")
            if m in owner:
                raise NetError(f"{m}: is a member of both {owner[m]} and {w}")
            owner[m] = w
            if is_protected(m):
                raise NetError(f"{w}: {m} can't be enslaved")
            mt = by[m]["type"] if m in by and by[m]["type"] != "ethernet" else (live_by[m]["kind"] if m in live_by else None)
            if mt is None:
                raise NetError(f"{w}: member {m} does not exist")
            if it["type"] == "bond" and mt not in MEMBER_KINDS:
                raise NetError(f"{w}: bond members must be physical NICs ({m} is a {mt})")
            if it["type"] == "bridge" and mt not in MEMBER_KINDS + ("bond", "vlan"):
                raise NetError(f"{w}: {m} ({mt}) can't be a bridge port")
            if mt == "wireless":
                raise NetError(f"{w}: wireless NICs can't be bonded or bridged")
            if m in by and (by[m]["ipv4"]["method"] != "none" or by[m]["ipv6"]["method"] != "none"):
                raise NetError(f"{m}: is a member of {w}, so it can't have its own IP settings — set them on {w}")
            if m in by and by[m]["type"] == "vlan" and by[m]["parent"] == w:
                raise NetError(f"{m}: VLAN of {w} can't also be its port")
    for it in out:
        if it["type"] == "vlan":
            p = it["parent"]
            pt = by[p]["type"] if p in by else (live_by[p]["kind"] if p in live_by else None)
            if pt is None:
                raise NetError(f"{it['name']}: parent {p} does not exist")
            if pt not in MEMBER_KINDS + ("bond", "bridge"):
                raise NetError(f"{it['name']}: can't create a VLAN on a {pt}")
            if p in owner and owner[p] and by.get(owner[p], {}).get("type") == "bond":
                raise NetError(f"{it['name']}: {p} is a bond member; put the VLAN on {owner[p]} instead")
    gws4 = [i["name"] for i in out if i["ipv4"].get("gateway")]
    gws6 = [i["name"] for i in out if i["ipv6"].get("gateway")]
    if len(gws4) > 1:
        raise NetError(f"only one IPv4 default gateway allowed (set on {', '.join(gws4)})")
    if len(gws6) > 1:
        raise NetError(f"only one IPv6 default gateway allowed (set on {', '.join(gws6)})")
    return {"interfaces": out}


def members_of(cfg: dict) -> set[str]:
    return {m for i in cfg.get("interfaces", []) for m in i.get("members", [])}


# ----------------------------------------------------------------- planning
def _order(cfg: dict) -> list[dict]:
    """Creation order: bonds, VLANs on non-bridges, bridges, VLANs on bridges, ethernet."""
    ifs = cfg.get("interfaces", [])
    br = {i["name"] for i in ifs if i["type"] == "bridge"}
    rank = {"bond": 0, "vlan": 1, "bridge": 2, "ethernet": 4}
    return sorted(ifs, key=lambda i: (3 if i["type"] == "vlan" and i["parent"] in br else rank[i["type"]]))


def plan(prev: dict, new: dict, live: dict) -> list[tuple]:
    """Return steps to go from `prev` (last applied VirtDeck config) to `new` on the `live` host.

    Steps: ("ip", [args...]) | ("dhcp", iface, "start"|"stop") | ("kill_dhcp", iface)
           | ("sysctl", key, value) | ("resolv", [servers], iface) | ("unmanage", [dhcpcd], [all])
    """
    L = {l["name"]: l for l in live["links"]}
    P = {i["name"]: i for i in prev.get("interfaces", [])}
    N = {i["name"]: i for i in new.get("interfaces", [])}
    steps: list[tuple] = []
    ip = lambda *a: steps.append(("ip", list(a)))  # noqa: E731

    new_members = {m: i["name"] for i in new.get("interfaces", []) for m in i.get("members", [])}

    # 1. Release members that leave a master, delete virtual interfaces no longer wanted.
    for name, it in P.items():
        for m in it.get("members", []):
            if new_members.get(m) != name and m in L and L[m].get("master") == name:
                ip("link", "set", "dev", m, "nomaster")
                ip("link", "set", "dev", m, "up")
    for it in reversed(_order(prev)):
        name = it["name"]
        if name in N and N[name]["type"] == it["type"]:
            continue
        if it["type"] in VIRTUAL and name in L:
            if it["ipv4"]["method"] == "dhcp":
                steps.append(("dhcp", name, "stop"))
            ip("link", "del", "dev", name)
        elif it["type"] == "ethernet" and name in L:
            if it["ipv4"]["method"] == "dhcp":
                steps.append(("dhcp", name, "stop"))
            if name not in new_members:
                ip("addr", "flush", "dev", name, "scope", "global")

    # Members must not run their own DHCP clients or keep addresses.
    # dhcpcd's denyinterfaces: members + statically addressed (a master dhcpcd may still serve our DHCP ifaces).
    deny = sorted(set(new_members) | {i["name"] for i in new.get("interfaces", []) if i["ipv4"]["method"] == "static"})
    # NetworkManager / systemd-networkd: everything VirtDeck configures, plus enslaved ports.
    owned = sorted(set(new_members) | {i["name"] for i in new.get("interfaces", [])})
    steps.append(("unmanage", deny, owned))

    recreated: set[str] = set()
    # 2. Create / update in dependency order.
    for it in _order(new):
        name, typ = it["name"], it["type"]
        cur = L.get(name)
        if typ == "bond":
            params = ["mode", it["mode"], "miimon", str(it["miimon"])]
            if "lacp_rate" in it:
                params += ["lacp_rate", it["lacp_rate"]]
            if "xmit_hash_policy" in it:
                params += ["xmit_hash_policy", it["xmit_hash_policy"]]
            if cur and cur.get("bond", {}).get("mode") not in (None, it["mode"]):
                ip("link", "del", "dev", name)
                recreated.add(name)
                cur = None
            if not cur:
                ip("link", "add", "name", name, "type", "bond", *params)
            else:
                b = cur.get("bond", {})
                if (b.get("miimon") != it["miimon"] or b.get("lacp_rate") not in (None, it.get("lacp_rate"))
                        or b.get("xmit_hash_policy") not in (None, it.get("xmit_hash_policy"))):
                    ip("link", "set", "dev", name, "down")
                    ip("link", "set", "dev", name, "type", "bond", *params[2:])
            for m in it["members"]:
                if not cur or L.get(m, {}).get("master") != name or name in recreated:
                    steps.append(("kill_dhcp", m))
                    ip("link", "set", "dev", m, "down")
                    ip("addr", "flush", "dev", m, "scope", "global")
                    if L.get(m, {}).get("master") and L[m]["master"] != name:
                        ip("link", "set", "dev", m, "nomaster")
                    ip("link", "set", "dev", m, "master", name)
            if it.get("primary"):
                ip("link", "set", "dev", name, "type", "bond", "primary", it["primary"])
        elif typ == "vlan":
            if cur and (cur.get("vlan", {}).get("id") != it["vlan_id"] or cur.get("parent") != it["parent"]):
                ip("link", "del", "dev", name)
                cur = None
            if not cur:
                ip("link", "add", "link", it["parent"], "name", name, "type", "vlan", "id", str(it["vlan_id"]))
        elif typ == "bridge":
            opts = ["stp_state", "1" if it["stp"] else "0", "forward_delay", "1500" if it["stp"] else "0"]
            # only mention vlan_filtering when needed: some kernels are built without it
            if it["vlan_filtering"] or (cur and cur.get("bridge", {}).get("vlan_filtering")):
                opts += ["vlan_filtering", "1" if it["vlan_filtering"] else "0"]
            if not cur:
                ip("link", "add", "name", name, "type", "bridge", *opts)
            else:
                b = cur.get("bridge", {})
                if b.get("stp") != it["stp"] or b.get("vlan_filtering") != it["vlan_filtering"]:
                    ip("link", "set", "dev", name, "type", "bridge", *opts)
            if it["inherit_mac"] and it["members"]:
                first = it["members"][0]
                mac = L.get(first, {}).get("perm_mac")
                if mac and (not cur or cur.get("mac") != mac):
                    ip("link", "set", "dev", name, "address", mac)
            for m in it["members"]:
                if not cur or L.get(m, {}).get("master") != name or m in recreated:
                    steps.append(("kill_dhcp", m))
                    ip("addr", "flush", "dev", m, "scope", "global")
                    if L.get(m, {}).get("master") and L[m]["master"] != name:
                        ip("link", "set", "dev", m, "nomaster")
                    ip("link", "set", "dev", m, "master", name)
        # MTU + up
        if it.get("mtu") and (not cur or cur.get("mtu") != it["mtu"]):
            ip("link", "set", "dev", name, "mtu", str(it["mtu"]))
        for m in it.get("members", []):
            ip("link", "set", "dev", m, "up")
        ip("link", "set", "dev", name, "up")

    # 3. Addressing.
    for it in _order(new):
        name = it["name"]
        cur = L.get(name) or {"addresses": []}
        old = P.get(name, {})
        cur4 = [a["address"] for a in cur["addresses"] if a["family"] == "inet"]
        cur6 = [a["address"] for a in cur["addresses"] if a["family"] == "inet6" and not a["address"].startswith("fe80")]
        m4, om4 = it["ipv4"]["method"], old.get("ipv4", {}).get("method")
        if m4 != "dhcp" and om4 == "dhcp":
            steps.append(("dhcp", name, "stop"))
        if m4 == "static":
            want = it["ipv4"]["addresses"]
            for a in cur4:
                if a not in want:
                    ip("addr", "del", a, "dev", name)
            for a in want:
                if a not in cur4:
                    ip("addr", "add", a, "dev", name)
            if it["ipv4"].get("gateway"):
                ip("route", "replace", "default", "via", it["ipv4"]["gateway"], "dev", name)
        elif m4 == "dhcp":
            if om4 == "static":
                for a in cur4:
                    ip("addr", "del", a, "dev", name)
            steps.append(("dhcp", name, "start"))
        elif m4 == "none" and om4 in ("static", "dhcp"):
            for a in cur4:
                ip("addr", "del", a, "dev", name)

        m6 = it["ipv6"]["method"]
        if m6 == "auto":
            steps.append(("sysctl", f"net/ipv6/conf/{name}/accept_ra", "2"))
            steps.append(("sysctl", f"net/ipv6/conf/{name}/autoconf", "1"))
        elif m6 == "static":
            steps.append(("sysctl", f"net/ipv6/conf/{name}/autoconf", "0"))
            want = it["ipv6"]["addresses"]
            for a in cur6:
                if a not in want:
                    ip("-6", "addr", "del", a, "dev", name)
            for a in want:
                if a not in cur6:
                    ip("-6", "addr", "add", a, "dev", name)
            if it["ipv6"].get("gateway"):
                ip("-6", "route", "replace", "default", "via", it["ipv6"]["gateway"], "dev", name)

    with_dns = [i for i in new.get("interfaces", []) if i["ipv4"]["method"] == "static" and i.get("dns")]
    dns = [d for i in with_dns for d in i["dns"]]
    if dns:
        steps.append(("resolv", list(dict.fromkeys(dns))[:3], with_dns[0]["name"]))
    return steps


def describe(steps: list[tuple]) -> list[str]:
    out = []
    for s in steps:
        if s[0] == "ip":
            out.append("ip " + " ".join(s[1]))
        elif s[0] == "dhcp":
            out.append(f"# {s[2]} DHCP client on {s[1]}")
        elif s[0] == "kill_dhcp":
            out.append(f"# stop any DHCP client running on {s[1]}")
        elif s[0] == "sysctl":
            out.append(f"sysctl -w {s[1].replace('/', '.')}={s[2]}")
        elif s[0] == "resolv":
            out.append("# /etc/resolv.conf: " + ", ".join(s[1]))
        elif s[0] == "unmanage":
            if s[2]:
                out.append("# NetworkManager / systemd-networkd / dhcpcd: leave " + " ".join(s[2]) + " to VirtDeck")
        elif s[0] == "dhcpcd_deny":
            if s[1]:
                out.append("# dhcpcd.conf: denyinterfaces " + " ".join(s[1]))
    return out


# ------------------------------------------------------------------- export
def export_ifupdown(cfg: dict) -> str:
    """Render ifupdown-ng (/etc/network/interfaces, Alpine) syntax."""
    lines = ["# Generated by VirtDeck — ifupdown-ng syntax (Alpine /etc/network/interfaces)", ""]
    mem = members_of(cfg)
    for it in _order(cfg):
        n = it["name"]
        lines.append(f"auto {n}")
        lines.append(f"iface {n}")
        if it["type"] == "bond":
            lines.append(f"\tbond-members {' '.join(it['members'])}")
            lines.append(f"\tbond-mode {it['mode']}")
            lines.append(f"\tbond-miimon {it['miimon']}")
            if it.get("lacp_rate"):
                lines.append(f"\tbond-lacp-rate {it['lacp_rate']}")
            if it.get("xmit_hash_policy"):
                lines.append(f"\tbond-xmit-hash-policy {it['xmit_hash_policy']}")
            if it.get("primary"):
                lines.append(f"\tbond-primary {it['primary']}")
        elif it["type"] == "bridge":
            lines.append(f"\tbridge-ports {' '.join(it['members']) or 'none'}")
            lines.append(f"\tbridge-stp {'on' if it['stp'] else 'off'}")
            if it["vlan_filtering"]:
                lines.append("\tbridge-vlan-aware yes")
        elif it["type"] == "vlan":
            lines.append(f"\tvlan-raw-device {it['parent']}")
            lines.append(f"\tvlan-id {it['vlan_id']}")
        if it.get("mtu"):
            lines.append(f"\tmtu {it['mtu']}")
        v4, v6 = it["ipv4"], it["ipv6"]
        if v4["method"] == "dhcp":
            lines.append("\tuse dhcp")
        for a in v4.get("addresses", []) + v6.get("addresses", []):
            lines.append(f"\taddress {a}")
        if v4.get("gateway"):
            lines.append(f"\tgateway {v4['gateway']}")
        if v6.get("gateway"):
            lines.append(f"\tgateway {v6['gateway']}")
        if v6["method"] == "auto":
            lines.append("\tuse ipv6-ra")
        lines.append("")
    ports = []
    for m in sorted(mem - {i["name"] for i in cfg.get("interfaces", [])}):
        ports += [f"auto {m}", f"iface {m}", "\t# member port — no address", ""]
    return "\n".join(lines[:2] + ports + lines[2:])


def export_shell(cfg: dict, live: dict) -> str:
    steps = plan({"interfaces": []}, cfg, {"links": [l for l in live["links"] if l["name"] not in
                                                    {i["name"] for i in cfg["interfaces"] if i["type"] in VIRTUAL}],
                                           "routes": []})
    return "#!/bin/sh\n# Generated by VirtDeck — equivalent iproute2 commands\nset -e\n" + "\n".join(describe(steps)) + "\n"
