"""TLS for the web UI: a self-signed certificate by default.

Modes (config key TLS, default "self-signed"):
  self-signed  generate /etc/virtdeck/tls/selfsigned.{crt,key} on first start (as root,
               before privileges are dropped) and renew it when < 30 days remain
  custom       CERTFILE + KEYFILE are set: use those, never touch them
  off          plain HTTP (e.g. behind a TLS-terminating reverse proxy)

CLI (used by the installer, handy for admins):
  python -m virtdeck.tls            ensure the certificate exists, print its details
  python -m virtdeck.tls --renew    force a new self-signed certificate
"""
from __future__ import annotations

import datetime as dt
import grp
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile

TLS_DIR = os.environ.get("VIRTDECK_TLS_DIR", "/etc/virtdeck/tls")
VALID_DAYS = 825        # stays within what every browser accepts for a server cert
RENEW_DAYS = 30
OFF_VALUES = ("off", "0", "no", "false", "none", "http", "disabled")


class TLSError(Exception):
    pass


def self_paths() -> tuple[str, str]:
    return os.path.join(TLS_DIR, "selfsigned.crt"), os.path.join(TLS_DIR, "selfsigned.key")


def mode(cfg: dict) -> str:
    if cfg.get("TLS", "self-signed").strip().lower() in OFF_VALUES:
        return "off"
    if cfg.get("CERTFILE") and cfg.get("KEYFILE"):
        return "custom"
    return "self-signed"


def _openssl() -> str:
    exe = shutil.which("openssl")
    if not exe:
        raise TLSError("openssl not found — install it, or set TLS=off / CERTFILE+KEYFILE")
    return exe


def host_identities() -> tuple[list[str], list[str]]:
    """Names and IP addresses the UI is likely reached by (for subjectAltName)."""
    names = []
    for n in (socket.gethostname(), socket.getfqdn(), "localhost"):
        if n and n not in names and not n.replace(".", "").isdigit():
            names.append(n)
    ips = ["127.0.0.1", "::1"]
    ip = shutil.which("ip") or "/sbin/ip"
    try:
        out = subprocess.run([ip, "-j", "addr", "show"], capture_output=True, text=True, timeout=10).stdout
        for link in json.loads(out or "[]"):
            for a in link.get("addr_info", []):
                if a.get("scope") == "global" and a.get("local") and a["local"] not in ips:
                    ips.append(a["local"])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return names, ips


def cert_info(cert: str) -> dict:
    """Expiry, fingerprint and SANs of a PEM certificate (via openssl)."""
    exe = _openssl()
    r = subprocess.run([exe, "x509", "-in", cert, "-noout", "-enddate", "-fingerprint", "-sha256",
                        "-ext", "subjectAltName"], capture_output=True, text=True, timeout=15)
    if r.returncode != 0:
        # very old openssl lacks -ext: retry without SANs
        r = subprocess.run([exe, "x509", "-in", cert, "-noout", "-enddate", "-fingerprint", "-sha256"],
                           capture_output=True, text=True, timeout=15)
        if r.returncode != 0:
            raise TLSError(f"can't read {cert}: {r.stderr.strip()}")
    info = {"path": cert, "not_after": None, "days_left": None, "fingerprint": None, "san": []}
    for line in r.stdout.splitlines():
        line = line.strip()
        if line.startswith("notAfter="):
            when = dt.datetime.strptime(" ".join(line.split("=", 1)[1].split()), "%b %d %H:%M:%S %Y %Z")
            when = when.replace(tzinfo=dt.timezone.utc)
            info["not_after"] = when.isoformat()
            info["days_left"] = (when - dt.datetime.now(dt.timezone.utc)).days
        elif "Fingerprint=" in line:
            info["fingerprint"] = line.split("=", 1)[1]
        elif line.startswith(("DNS:", "IP Address:")):
            info["san"] = [p.strip() for p in line.split(",")]
    return info


def generate(cert: str, key: str, group: str | None = None) -> dict:
    """Create a new self-signed certificate (EC P-256) for this host."""
    exe = _openssl()
    names, ips = host_identities()
    san = [f"DNS:{n}" for n in names] + [f"IP:{ipaddress.ip_address(i)}" for i in ips]
    os.makedirs(os.path.dirname(cert), exist_ok=True)
    gid = None
    if group and os.geteuid() == 0:
        try:
            gid = grp.getgrnam(group).gr_gid
        except KeyError:
            gid = None
    with tempfile.TemporaryDirectory(dir=os.path.dirname(cert)) as tmp:
        tk, tc = os.path.join(tmp, "k.pem"), os.path.join(tmp, "c.pem")
        r = subprocess.run([
            exe, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
            "-sha256", "-nodes", "-days", str(VALID_DAYS),
            "-subj", f"/CN={names[0]}/O=VirtDeck self-signed",
            "-addext", f"subjectAltName={','.join(san)}",
            "-addext", "basicConstraints=critical,CA:FALSE",
            "-addext", "keyUsage=critical,digitalSignature",
            "-addext", "extendedKeyUsage=serverAuth",
            "-keyout", tk, "-out", tc,
        ], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise TLSError(f"openssl failed: {r.stderr.strip()[-300:]}")
        os.chmod(tk, 0o640)
        os.chmod(tc, 0o644)
        if gid is not None:
            os.chown(tk, 0, gid)  # the web app runs as the service account: it must read the key
            os.chown(os.path.dirname(cert), 0, gid)
            os.chmod(os.path.dirname(cert), 0o750)
        os.replace(tk, key)
        os.replace(tc, cert)
    return cert_info(cert)


def ensure(cfg: dict, group: str | None = None, renew: bool = False) -> tuple[str | None, str | None, str]:
    """Return (certfile, keyfile, message). (None, None, why) means: serve plain HTTP."""
    m = mode(cfg)
    if m == "off":
        return None, None, "TLS disabled (TLS=off) — serving plain HTTP"
    if m == "custom":
        cert, key = cfg["CERTFILE"], cfg["KEYFILE"]
        for f in (cert, key):
            if not os.path.isfile(f):
                raise TLSError(f"{f} does not exist (CERTFILE/KEYFILE)")
        return cert, key, f"using certificate {cert}"
    cert, key = self_paths()
    reason = None
    if renew:
        reason = "renewal requested"
    elif not (os.path.isfile(cert) and os.path.isfile(key)):
        reason = "no certificate yet"
    else:
        try:
            info = cert_info(cert)
            if info["days_left"] is not None and info["days_left"] < RENEW_DAYS:
                reason = f"expires in {info['days_left']} days"
        except TLSError as e:
            reason = f"unreadable ({e})"
    if reason:
        if os.geteuid() != 0:
            raise TLSError(f"self-signed certificate needed ({reason}) but not running as root")
        info = generate(cert, key, group)
        return cert, key, f"generated self-signed certificate ({reason}); SHA-256 {info['fingerprint']}"
    return cert, key, f"self-signed certificate valid for {info['days_left']} more days; SHA-256 {info['fingerprint']}"


def main(argv: list[str]) -> int:
    from .config import load_config
    cfg = load_config()
    try:
        cert, _key, msg = ensure(cfg, cfg.get("RUN_AS", "virtdeck"), renew="--renew" in argv)
    except TLSError as e:
        print(f"TLS error: {e}", file=sys.stderr)
        return 1
    print(msg)
    if cert:
        info = cert_info(cert)
        print(f"certificate:  {cert}")
        print(f"expires:      {info['not_after']}")
        print(f"fingerprint:  SHA-256 {info['fingerprint']}")
        if info["san"]:
            print(f"valid for:    {', '.join(info['san'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
