"""VirtDeck network helper — the only part of VirtDeck that runs as root.

It listens on a Unix socket (root:virtdeck 0660, peer uid checked) and accepts a tiny
JSON protocol from the web app:

  {"op": "status"}                         -> committed config + pending rollback info
  {"op": "plan",    "config": {...}}       -> validated config + command preview
  {"op": "apply",   "config": {...}, "timeout": 90}
  {"op": "confirm"}                        -> make the pending config permanent
  {"op": "rollback"}                       -> revert the pending change now
  {"op": "terminal", "rows": 24, "cols": 80, "remote": "ip", "who": "admin"}
                                           -> runs login(1) on a new pty; the reply carries
                                              the pty master fd (SCM_RIGHTS) and the pid
  {"op": "terminal-close", "pid": 1234}    -> hang up a terminal session this helper started

Applied changes are reverted automatically unless confirmed before the timeout, so a
bad bridge/bond setup can't lock you out. Also used at boot:

  python -m virtdeck.netd --boot           (re-applies /etc/virtdeck/network.json)
"""
from __future__ import annotations

import ctypes
import fcntl
import grp
import ipaddress
import json
import os
import pty
import pwd
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import termios
import threading
import time

from . import hostnet
from .hostnet import NetError

CONF = os.environ.get("VIRTDECK_NETCONF", "/etc/virtdeck/network.json")
RUNDIR = os.environ.get("VIRTDECK_RUNDIR", "/run/virtdeck")
SOCK = os.path.join(RUNDIR, "netd.sock")
PENDING = os.path.join(RUNDIR, "net-pending.json")
BEGIN, END = "# BEGIN virtdeck (managed — do not edit)", "# END virtdeck"


def log(msg: str) -> None:
    sys.stderr.write(f"virtdeck-netd: {msg}\n")
    sys.stderr.flush()


# ------------------------------------------------------------- persistence
def load_committed() -> dict:
    try:
        with open(CONF) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"interfaces": []}
    except (OSError, ValueError) as e:
        log(f"cannot read {CONF}: {e}")
        return {"interfaces": []}


def save_json(path: str, data: dict, mode=0o640) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ------------------------------------------------- host integration (paths)
# VIRTDECK_SYSROOT lets the tests point these at a scratch directory.
SYSROOT = os.environ.get("VIRTDECK_SYSROOT", "")
DHCPCD_CONF = SYSROOT + "/etc/dhcpcd.conf"
NM_DIR = SYSROOT + "/etc/NetworkManager"
NM_CONF = NM_DIR + "/conf.d/90-virtdeck.conf"
NETWORKD_DIR = SYSROOT + "/etc/systemd/network"
NETWORKD_FILE = NETWORKD_DIR + "/00-virtdeck-unmanaged.network"
RESOLV = SYSROOT + "/etc/resolv.conf"


def _run(cmd: list[str], timeout: int = 15) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"{cmd[0]}: {e}")
        return None


def is_systemd() -> bool:
    return os.path.isdir("/run/systemd/system")


def nm_running() -> bool:
    if not shutil.which("nmcli"):
        return False
    r = _run(["nmcli", "-t", "-f", "RUNNING", "general"], 10)
    return bool(r and r.returncode == 0 and r.stdout.strip() == "running")


def networkd_running() -> bool:
    return os.path.isdir("/run/systemd/netif") and bool(shutil.which("networkctl"))


# -------------------------------------------------------------- DHCP clients
def _client() -> str | None:
    for c in ("udhcpc", "dhcpcd", "dhclient"):
        if shutil.which(c):
            return c
    return None


def _pidfile(iface: str) -> str:
    return os.path.join(RUNDIR, f"dhcp-{iface}.pid")


def _unit(iface: str) -> str:
    # Interface names are validated (A-Z a-z 0-9 . _ -), all legal in unit names.
    return f"virtdeck-dhcp-{iface}.service"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _dhcpcd_master() -> bool:
    for pf in ("/run/dhcpcd/pid", "/run/dhcpcd.pid", "/var/run/dhcpcd.pid", "/var/run/dhcpcd/pid"):
        try:
            if _alive(int(open(pf).read().split()[0])):
                return True
        except (OSError, ValueError, IndexError):
            continue
    return False


def dhcp_start(iface: str) -> None:
    c = _client()
    if c is None:
        raise NetError("no DHCP client found (install dhcpcd, udhcpc/busybox or dhclient)")
    if is_systemd() and shutil.which("systemd-run"):
        # Own transient unit, so restarting virtdeck.service doesn't kill the DHCP client.
        unit = _unit(iface)
        r = _run(["systemctl", "is-active", "--quiet", unit])
        if r and r.returncode == 0:
            return
        fg = {"udhcpc": ["udhcpc", "-f", "-R", "-i", iface, "-x", f"hostname:{socket.gethostname()}"],
              "dhcpcd": ["dhcpcd", "-B", "-q", iface],
              "dhclient": ["dhclient", "-d", iface]}[c]
        _run(["systemctl", "reset-failed", unit])
        r = _run(["systemd-run", f"--unit={unit}", "--collect", "--quiet",
                  f"--description=VirtDeck DHCP client for {iface}",
                  "-p", "Restart=on-failure", "-p", "RestartSec=5", *fg], 30)
        if r and r.returncode != 0:
            log(f"dhcp start on {iface}: {r.stderr.strip()}")
        return
    pf = _pidfile(iface)
    try:
        if _alive(int(open(pf).read().strip())):
            return
    except (OSError, ValueError):
        pass
    if c == "udhcpc":
        cmd = ["udhcpc", "-b", "-R", "-i", iface, "-p", pf, "-x", f"hostname:{socket.gethostname()}"]
    elif c == "dhcpcd":
        cmd = ["dhcpcd", "-b", "-q", iface]  # joins a running master dhcpcd, else starts a per-iface one
    else:
        cmd = ["dhclient", "-nw", "-pf", pf, iface]
    r = _run(cmd, 30)
    if r and r.returncode != 0:
        log(f"dhcp start on {iface}: {r.stderr.strip()}")


def dhcp_stop(iface: str) -> None:
    c = _client()
    if is_systemd() and shutil.which("systemctl"):
        _run(["systemctl", "stop", _unit(iface)])
    pf = _pidfile(iface)
    if c == "dhcpcd":
        _run(["dhcpcd", "-x", iface])
    elif c == "dhclient":
        _run(["dhclient", "-r", "-pf", pf, iface])
    try:
        pid = int(open(pf).read().strip())
        os.kill(pid, signal.SIGTERM)
    except (OSError, ValueError):
        pass
    try:
        os.unlink(pf)
    except OSError:
        pass


def kill_dhcp_on(iface: str) -> list[list[str]]:
    """Stop any DHCP client process bound to iface. Returns their argv for possible restart."""
    killed = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            argv = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
            argv = [a.decode(errors="replace") for a in argv if a]
        except OSError:
            continue
        if not argv or os.path.basename(argv[0]) not in ("udhcpc", "dhcpcd", "dhclient", "udhcpc6"):
            continue
        hit = iface in argv or any(a in (f"-i{iface}", f"--interface={iface}") for a in argv)
        if not hit:
            continue
        if os.path.basename(argv[0]) == "dhcpcd" and len([a for a in argv[1:] if not a.startswith("-")]) == 0:
            continue  # master dhcpcd — handled via denyinterfaces
        try:
            os.kill(int(pid), signal.SIGTERM)
            killed.append(argv)
        except OSError:
            pass
    if _client() == "dhcpcd" and _dhcpcd_master():
        _run(["dhcpcd", "-x", iface])
    return killed


# ------------------------------------------- keep other network managers away
def dhcpcd_deny(ifaces: list[str]) -> None:
    if not os.path.exists(DHCPCD_CONF):
        return
    text = open(DHCPCD_CONF).read()
    text = re.sub(rf"\n?{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "\n", text, flags=re.S).rstrip("\n") + "\n"
    if ifaces:
        text += f"\n{BEGIN}\ndenyinterfaces {' '.join(ifaces)}\n{END}\n"
    with open(DHCPCD_CONF, "w") as f:
        f.write(text)
    if _dhcpcd_master():
        _run(["dhcpcd", "-n"])


def _write_or_remove(path: str, body: str | None) -> bool:
    """Returns True if the file changed."""
    try:
        old = open(path).read()
    except OSError:
        old = None
    if body == old:
        return False
    if body is None:
        os.unlink(path)
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(body)
    return True


def _nm_listed() -> list[str]:
    try:
        m = re.search(r"^match-device=(.*)$", open(NM_CONF).read(), flags=re.M)
    except OSError:
        return []
    return [x.split(":", 1)[1] for x in re.split(r"[,;]", m.group(1)) if x.startswith("interface-name:")] if m else []


def nm_unmanage(ifaces: list[str]) -> None:
    """Tell NetworkManager to leave VirtDeck's interfaces alone (persistently + right now)."""
    if not os.path.isdir(NM_DIR):
        return
    before = set(_nm_listed())
    body = None
    if ifaces:
        body = ("# Managed by VirtDeck: these interfaces are configured by VirtDeck, not NetworkManager.\n"
                "[device-90-virtdeck-unmanaged]\n"
                f"match-device={','.join('interface-name:' + i for i in ifaces)}\n"
                "managed=0\n")
    changed = _write_or_remove(NM_CONF, body)
    if nm_running():
        for i in ifaces:
            _run(["nmcli", "device", "set", i, "managed", "no"])
        for i in sorted(before - set(ifaces)):
            _run(["nmcli", "device", "set", i, "managed", "yes"])
        if changed:
            _run(["nmcli", "general", "reload", "conf"])


def networkd_unmanage(ifaces: list[str]) -> None:
    """Make systemd-networkd (incl. netplan-generated config) ignore VirtDeck's interfaces."""
    if not os.path.isdir(NETWORKD_DIR):
        return
    body = None
    if ifaces:
        body = ("# Managed by VirtDeck: these interfaces are configured by VirtDeck, not systemd-networkd.\n"
                "# Sorts before other .network files (e.g. netplan's 10-*), so it wins the match.\n"
                f"[Match]\nName={' '.join(ifaces)}\n\n[Link]\nUnmanaged=yes\n")
    if _write_or_remove(NETWORKD_FILE, body) and networkd_running():
        _run(["networkctl", "reload"])


def unmanage(dhcpcd_list: list[str], all_list: list[str]) -> None:
    dhcpcd_deny(dhcpcd_list)
    nm_unmanage(all_list)
    networkd_unmanage(all_list)


def write_resolv(servers: list[str], iface: str | None = None) -> None:
    # systemd-resolved: /etc/resolv.conf is a symlink to its stub — configure the link instead.
    try:
        target = os.readlink(RESOLV)
    except OSError:
        target = ""
    if "systemd" in target and iface and shutil.which("resolvectl"):
        _run(["resolvectl", "dns", iface, *servers])
        _run(["resolvectl", "domain", iface, "~."])
        return
    body = "# Generated by VirtDeck\n" + "".join(f"nameserver {s}\n" for s in servers)
    try:
        if os.path.islink(RESOLV):
            os.unlink(RESOLV)  # e.g. resolvconf's symlink: replace, don't write through it
        with open(RESOLV, "w") as f:
            f.write(body)
    except OSError as e:
        log(f"resolv.conf: {e}")


# ----------------------------------------------------------------- executor
class Executor:
    def __init__(self, dry_run: bool = False):
        self.dry = dry_run
        self.killed: list[list[str]] = []
        self.log: list[str] = []

    def run(self, steps: list[tuple], stop_on_error=True) -> list[str]:
        errors = []
        for s in steps:
            self.log += hostnet.describe([s])
            if self.dry:
                continue
            try:
                kind = s[0]
                if kind == "ip":
                    r = subprocess.run([hostnet.IP, *s[1]], capture_output=True, text=True, timeout=30)
                    if r.returncode != 0:
                        err = r.stderr.strip()
                        if "File exists" in err and s[1][:2] in (["addr", "add"], ["-6", "addr"]):
                            continue
                        raise NetError(f"ip {' '.join(s[1])}: {err}")
                elif kind == "dhcp":
                    (dhcp_start if s[2] == "start" else dhcp_stop)(s[1])
                elif kind == "kill_dhcp":
                    self.killed += kill_dhcp_on(s[1])
                elif kind == "sysctl":
                    with open(f"/proc/sys/{s[1]}", "w") as f:
                        f.write(s[2])
                elif kind == "resolv":
                    write_resolv(s[1], s[2] if len(s) > 2 else None)
                elif kind == "unmanage":
                    unmanage(s[1], s[2])
                elif kind == "dhcpcd_deny":  # plans from older versions
                    dhcpcd_deny(s[1])
            except (NetError, OSError, subprocess.TimeoutExpired) as e:
                errors.append(str(e))
                log(str(e))
                if stop_on_error:
                    raise NetError(str(e)) from e
        return errors


def restore_snapshot(snap: dict, touched: set[str]) -> None:
    """Best effort: put addresses/default routes of touched interfaces back as they were."""
    try:
        live = {l["name"]: l for l in hostnet.read_state()["links"]}
    except NetError:
        return
    for l in snap["links"]:
        n = l["name"]
        if n not in touched or n not in live:
            continue
        if l.get("master") is None and live[n].get("master"):
            subprocess.run([hostnet.IP, "link", "set", "dev", n, "nomaster"], capture_output=True)
        if l.get("up"):
            subprocess.run([hostnet.IP, "link", "set", "dev", n, "up"], capture_output=True)
        have = {a["address"] for a in live[n]["addresses"]}
        for a in l["addresses"]:
            if a["address"] not in have and not a["address"].startswith("fe80"):
                fam = ["-6"] if a["family"] == "inet6" else []
                subprocess.run([hostnet.IP, *fam, "addr", "add", a["address"], "dev", n], capture_output=True)
    for r in snap.get("routes", []):
        if r.get("gateway") and r.get("dev") in live:
            fam = ["-6"] if r["family"] == "inet6" else []
            subprocess.run([hostnet.IP, *fam, "route", "replace", "default", "via", r["gateway"], "dev", r["dev"]],
                           capture_output=True)


# ------------------------------------------------------------------ service
class NetD:
    def __init__(self):
        self.lock = threading.RLock()
        self.terminals = Terminals()
        self.pending: dict | None = None
        self.timer: threading.Timer | None = None
        self.last_error: str | None = None
        self.last_event: str | None = None

    def status(self) -> dict:
        with self.lock:
            p = self.pending
            return {
                "committed": load_committed(),
                "pending": {"config": p["config"], "deadline": p["deadline"],
                            "remaining": max(0, int(p["deadline"] - time.time()))} if p else None,
                "last_error": self.last_error,
                "last_event": self.last_event,
                "dhcp_client": _client(),
                "dhcpcd_master": _dhcpcd_master(),
            }

    def plan(self, cfg: dict) -> dict:
        live = hostnet.read_state()
        prev = self.pending["config"] if self.pending else load_committed()
        new = hostnet.normalize(cfg, live, prev)
        return {"config": new, "commands": hostnet.describe(hostnet.plan(prev, new, live))}

    def apply(self, cfg: dict, timeout: int) -> dict:
        with self.lock:
            if self.pending:
                raise NetError("another change is waiting for confirmation — confirm or roll it back first")
            timeout = max(30, min(int(timeout or 90), 600))
            live = hostnet.read_state()
            prev = load_committed()
            new = hostnet.normalize(cfg, live, prev)
            steps = hostnet.plan(prev, new, live)
            touched = self._touched(prev, new)
            marker = {"prev": prev, "config": new, "snapshot": live, "touched": sorted(touched),
                      "deadline": time.time() + timeout, "killed": []}
            save_json(PENDING, marker, 0o600)
            ex = Executor()
            try:
                ex.run(steps)
            except NetError as e:
                marker["killed"] = ex.killed
                self.pending = marker
                self._rollback("apply failed")
                self.last_error = str(e)
                raise NetError(f"{e} — changes were rolled back") from e
            marker["killed"] = ex.killed
            save_json(PENDING, marker, 0o600)
            self.pending = marker
            self.timer = threading.Timer(timeout, self._timeout)
            self.timer.daemon = True
            self.timer.start()
            self.last_error = None
            self.last_event = f"applied {time.strftime('%H:%M:%S')}, awaiting confirmation"
            log(f"applied {len(steps)} steps; rollback in {timeout}s unless confirmed")
            return {"deadline": marker["deadline"], "remaining": timeout, "commands": ex.log}

    def confirm(self) -> None:
        with self.lock:
            if not self.pending:
                raise NetError("nothing to confirm")
            save_json(CONF, self.pending["config"])
            self._clear()
            self.last_event = f"confirmed {time.strftime('%H:%M:%S')}"
            log("change confirmed and saved")

    def rollback(self) -> None:
        with self.lock:
            if not self.pending:
                raise NetError("nothing to roll back")
            self._rollback("rolled back by user")

    def _timeout(self) -> None:
        with self.lock:
            if self.pending and time.time() >= self.pending["deadline"] - 0.5:
                self._rollback("not confirmed in time — rolled back automatically")

    def _rollback(self, why: str) -> None:
        p = self.pending
        if not p:
            return
        log(f"rolling back: {why}")
        try:
            live = hostnet.read_state()
            Executor().run(hostnet.plan(p["config"], p["prev"], live), stop_on_error=False)
        except NetError as e:
            log(f"rollback plan failed: {e}")
        restore_snapshot(p["snapshot"], set(p["touched"]))
        for argv in p.get("killed", []):
            try:
                subprocess.Popen(argv, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
        self._clear()
        self.last_event = f"{why} ({time.strftime('%H:%M:%S')})"

    def _clear(self) -> None:
        if self.timer:
            self.timer.cancel()
        self.timer = None
        self.pending = None
        try:
            os.unlink(PENDING)
        except OSError:
            pass

    @staticmethod
    def _touched(prev: dict, new: dict) -> set[str]:
        s = set()
        for c in (prev, new):
            for i in c.get("interfaces", []):
                s.add(i["name"])
                s.update(i.get("members", []))
                if i.get("parent"):
                    s.add(i["parent"])
        return s

    def recover(self) -> None:
        """A pending change survived a crash/restart: it was never confirmed, so revert it."""
        try:
            marker = json.load(open(PENDING))
        except (OSError, ValueError):
            return
        log("found unconfirmed change from a previous run — reverting")
        self.pending = marker
        self._rollback("unconfirmed change reverted after restart")

    # --------------------------------------------------------- socket server
    def handle(self, req: dict) -> dict:
        op = req.get("op")
        if op == "status":
            return self.status()
        if op == "plan":
            return self.plan(req.get("config") or {})
        if op == "apply":
            return self.apply(req.get("config") or {}, req.get("timeout", 90))
        if op == "confirm":
            self.confirm()
            return {"ok": True}
        if op == "rollback":
            self.rollback()
            return {"ok": True}
        if op == "terminal-close":
            self.terminals.close(int(req.get("pid", 0)))
            return {"ok": True}
        raise NetError(f"unknown op {op!r}")

    def serve(self, allowed_uids: set[int], gid: int | None) -> None:
        os.makedirs(RUNDIR, exist_ok=True)
        os.chmod(RUNDIR, 0o750)
        if gid is not None:
            os.chown(RUNDIR, 0, gid)
        try:
            os.unlink(SOCK)
        except OSError:
            pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(SOCK)
        os.chmod(SOCK, 0o660)
        if gid is not None:
            os.chown(SOCK, 0, gid)
        srv.listen(8)
        self.recover()
        log(f"listening on {SOCK}")
        while True:
            conn, _ = srv.accept()
            threading.Thread(target=self._conn, args=(conn, allowed_uids), daemon=True).start()

    def _terminal(self, conn: socket.socket, req: dict) -> None:
        try:
            pid, master = self.terminals.open(req.get("rows", 24), req.get("cols", 80),
                                              str(req.get("remote", "")), str(req.get("who", ""))[:64])
        except (NetError, OSError, ValueError, TypeError) as e:
            conn.sendall(json.dumps({"error": str(e)}).encode() + b"\n")
            return
        try:
            socket.send_fds(conn, [json.dumps({"result": {"pid": pid}}).encode() + b"\n"], [master])
        except OSError:
            self.terminals.close(pid)
        finally:
            os.close(master)  # the web app holds the only copy now

    def _conn(self, conn: socket.socket, allowed: set[int]) -> None:
        with conn:
            try:
                cred = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
                _pid, uid, _gid = struct.unpack("3i", cred)
                if uid not in allowed:
                    conn.sendall(b'{"error":"permission denied"}\n')
                    return
                conn.settimeout(30)
                buf = b""
                while not buf.endswith(b"\n") and len(buf) < 1_000_000:
                    chunk = conn.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
                req = json.loads(buf or b"{}")
                if req.get("op") == "terminal":
                    self._terminal(conn, req)
                    return
                try:
                    res = {"result": self.handle(req)}
                except (NetError, ValueError, TypeError, KeyError) as e:
                    res = {"error": str(e)}
                conn.sendall(json.dumps(res).encode() + b"\n")
            except (OSError, ValueError) as e:
                log(f"connection error: {e}")


# ------------------------------------------------------------- web terminal
TERM_MAX = 8
LOGIN_PATHS = ("/bin/login", "/usr/bin/login", "/sbin/login", "/usr/sbin/login")


def login_binary() -> str | None:
    return next((p for p in LOGIN_PATHS if os.access(p, os.X_OK)), None)


def _set_winsize(fd: int, rows: int, cols: int) -> None:
    rows = max(2, min(int(rows or 24), 500))
    cols = max(10, min(int(cols or 80), 1000))
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


def _session_pids(sid: int) -> list[int]:
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as f:
                    fields = f.read().rsplit(")", 1)[1].split()
                if int(fields[3]) == sid:  # field 6 (session), after pid and (comm)
                    out.append(int(d))
            except (OSError, IndexError, ValueError):
                pass
    return out


class Terminals:
    """login(1) sessions on ptys, like a getty: the user authenticates with a system
    account (PAM/shadow), so nothing runs as root unless someone logs in as root."""

    def __init__(self):
        self.procs: dict[int, dict] = {}
        self.lock = threading.Lock()

    def open(self, rows: int, cols: int, remote: str, who: str) -> tuple[int, int]:
        login = login_binary()
        if not login:
            raise NetError("login(1) not found on this host")
        with self.lock:
            if len(self.procs) >= TERM_MAX:
                raise NetError(f"Too many terminals open (max {TERM_MAX})")
        argv = [login]
        try:
            argv += ["-h", str(ipaddress.ip_address(remote))]
        except ValueError:
            pass
        env = {"TERM": "xterm-256color", "LANG": os.environ.get("LANG", "C.UTF-8"),
               "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"}
        # No fork() in this multi-threaded process: subprocess spawns from C (fork-safe), and a
        # fresh, single-threaded interpreter makes the pty its controlling terminal in a new
        # session before it becomes login(1) — what getty or pty.fork() would do.
        master, slave = pty.openpty()
        boot = ("import fcntl, os, sys, termios\n"
                "os.setsid()\n"
                "fcntl.ioctl(0, termios.TIOCSCTTY, 0)\n"
                "os.execve(sys.argv[1], sys.argv[1:], os.environ)\n")
        try:
            proc = subprocess.Popen([sys.executable, "-I", "-S", "-c", boot, *argv], stdin=slave, stdout=slave,
                                    stderr=slave, env=env, close_fds=True, cwd="/")
        except OSError:
            os.close(master)
            raise
        finally:
            os.close(slave)
        pid = proc.pid
        _set_winsize(master, rows, cols)
        with self.lock:
            self.procs[pid] = {"who": who, "remote": remote, "started": time.time()}
        log(f"terminal: login started (pid {pid}) for VirtDeck user {who!r} from {remote}")
        threading.Thread(target=self._reap, args=(pid, proc), daemon=True, name=f"term-{pid}").start()
        return pid, master

    def _reap(self, pid: int, proc: subprocess.Popen) -> None:
        proc.wait()
        with self.lock:
            info = self.procs.pop(pid, None)
        if info:
            # anything left in the session (background jobs) goes with it
            for p in _session_pids(pid):
                try:
                    os.kill(p, signal.SIGHUP)
                except OSError:
                    pass
            log(f"terminal: session {pid} ended after {int(time.time() - info['started'])}s")

    def close(self, pid: int) -> None:
        with self.lock:
            if pid not in self.procs:
                return
        for sig in (signal.SIGHUP, signal.SIGTERM):
            for p in _session_pids(pid) or [pid]:
                try:
                    os.kill(p, sig)
                except OSError:
                    pass
            for _ in range(20):
                time.sleep(0.1)
                if pid not in self.procs:
                    return
        for p in _session_pids(pid) or [pid]:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass


# ---------------------------------------------------------------- client
def open_terminal(rows: int, cols: int, remote: str, who: str) -> tuple[int, int]:
    """Ask the helper for a login session; returns (pid, pty master fd)."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(15)
    try:
        s.connect(SOCK)
    except OSError as e:
        raise NetError("the VirtDeck helper is not running (start VirtDeck through its service)") from e
    with s:
        s.sendall(json.dumps({"op": "terminal", "rows": rows, "cols": cols, "remote": remote, "who": who}).encode() + b"\n")
        msg, fds, _flags, _addr = socket.recv_fds(s, 65536, 1)
    res = json.loads(msg or b"{}")
    if "error" in res:
        for fd in fds:
            os.close(fd)
        raise NetError(res["error"])
    if not fds:
        raise NetError("the helper sent no terminal")
    return res["result"]["pid"], fds[0]


def call(req: dict, timeout: float = 120) -> dict:
    """Used by the (unprivileged) web app."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(SOCK)
    except OSError as e:
        raise NetError("host network helper is not running (start VirtDeck through its service)") from e
    with s:
        s.sendall(json.dumps(req).encode() + b"\n")
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    res = json.loads(buf or b"{}")
    if "error" in res:
        raise NetError(res["error"])
    return res.get("result", {})


# ------------------------------------------------------------- entrypoints
def set_pdeathsig() -> None:
    try:
        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass


def run_child(user: str, parent: int | None = None) -> None:
    """Started by run.py (as root) before it drops privileges and execs gunicorn."""
    set_pdeathsig()
    if parent is not None:
        if os.getppid() != parent:
            os._exit(0)  # the web app died before we armed PDEATHSIG — don't linger as an orphan

        def watchdog():
            # Belt and braces: some kernels/sandboxes never deliver PDEATHSIG.
            while True:
                time.sleep(2)
                if os.getppid() != parent:
                    log("web app exited — stopping network helper")
                    os._exit(0)
        threading.Thread(target=watchdog, daemon=True, name="parent-watchdog").start()
    try:
        pw = pwd.getpwnam(user)
        allowed, gid = {0, pw.pw_uid}, pw.pw_gid
    except KeyError:
        allowed, gid = {0}, None
    try:
        gid = grp.getgrnam(user).gr_gid
    except KeyError:
        pass
    NetD().serve(allowed, gid)


def boot() -> int:
    cfg = load_committed()
    if not cfg.get("interfaces"):
        return 0
    # Early at boot (systemd runs us before network-pre.target) udev may still be
    # naming NICs: wait briefly for every physical device the config refers to.
    virtual = {i["name"] for i in cfg["interfaces"] if i.get("type") in hostnet.VIRTUAL}
    needed = set()
    for i in cfg["interfaces"]:
        needed.update(i.get("members", []))
        if i.get("parent"):
            needed.add(i["parent"])
        if i.get("type") == "ethernet":
            needed.add(i["name"])
    needed -= virtual
    deadline = time.time() + float(os.environ.get("VIRTDECK_BOOT_WAIT", "30"))
    while True:
        missing = sorted(n for n in needed if not os.path.exists(f"/sys/class/net/{n}"))
        if not missing or time.time() > deadline:
            break
        time.sleep(0.5)
    if missing:
        log(f"boot: interfaces still missing after waiting: {', '.join(missing)} — applying the rest")
    try:
        live = hostnet.read_state()
        new = hostnet.normalize(cfg, live, cfg)
        errs = Executor().run(hostnet.plan(cfg, new, live), stop_on_error=False)
    except NetError as e:
        log(f"boot apply failed: {e}")
        return 1
    log(f"boot apply done ({len(errs)} errors)")
    return 1 if errs else 0


if __name__ == "__main__":
    if "--boot" in sys.argv:
        mp = shutil.which("modprobe") or "/sbin/modprobe"
        for mod in ("bonding", "8021q", "bridge"):
            try:
                subprocess.run([mp, mod], capture_output=True, timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                pass
        sys.exit(boot())
    if "--dry-run" in sys.argv:
        cfg = json.load(open(sys.argv[-1])) if sys.argv[-1].endswith(".json") else load_committed()
        live = hostnet.read_state()
        print("\n".join(hostnet.describe(hostnet.plan({"interfaces": []}, hostnet.normalize(cfg, live), live))))
        sys.exit(0)
    print(__doc__)
