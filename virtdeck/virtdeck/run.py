"""Service entry point: reads the config, drops privileges, execs gunicorn.

Used by every init flavour (OpenRC, runit, s6, dinit) so they all behave the same:
    /opt/virtdeck/venv/bin/python -m virtdeck.run
"""
from __future__ import annotations

import grp
import os
import pwd
import sys

from . import __version__, tls
from .config import load_config


def drop_privileges(user: str) -> None:
    if os.geteuid() != 0 or not user or user == "root":
        return
    pw = pwd.getpwnam(user)
    home = pw.pw_dir or ""
    if home.startswith("/var/lib/") and not os.path.isdir(home):
        # gunicorn (>= 27) keeps a control socket in $HOME; give the service account its home.
        os.makedirs(home, mode=0o750, exist_ok=True)
        os.chown(home, pw.pw_uid, pw.pw_gid)
    os.initgroups(user, pw.pw_gid)  # picks up supplementary groups, e.g. libvirt
    os.setgid(pw.pw_gid)
    os.setuid(pw.pw_uid)
    os.environ["HOME"] = pw.pw_dir or "/"
    os.environ["USER"] = user


def main() -> None:
    cfg = load_config()
    bind = cfg.get("BIND") or "0.0.0.0:9090"
    threads = cfg.get("THREADS", "32")
    user = cfg.get("RUN_AS", "virtdeck")

    # TLS (self-signed by default). Generated/renewed here, while still root.
    certfile = keyfile = None
    try:
        certfile, keyfile, msg = tls.ensure(cfg, group=user)
        sys.stderr.write(f"virtdeck: {msg}\n")
    except tls.TLSError as e:
        sys.stderr.write(f"virtdeck: WARNING: TLS unavailable: {e} — serving plain HTTP\n")

    if os.geteuid() == 0 and cfg.get("HOSTNET", "1") == "1":
        # Root helper for host network changes; dies with the web app (PR_SET_PDEATHSIG).
        parent = os.getpid()
        pid = os.fork()
        if pid == 0:
            from . import netd
            try:
                netd.run_child(user, parent)
            finally:
                os._exit(1)

    drop_privileges(user)
    try:
        groups = [grp.getgrgid(g).gr_name for g in os.getgroups()]
    except KeyError:
        groups = []
    scheme = "https" if certfile else "http"
    sys.stderr.write(f"virtdeck {__version__}: starting on {scheme}://{bind} as {pwd.getpwuid(os.getuid()).pw_name} groups={groups}\n")

    # `python -m gunicorn` rather than venv/bin/gunicorn: with --system-site-packages pip skips
    # installing gunicorn when the distro already ships it, and then no launcher script exists.
    py = sys.executable
    # One worker on purpose: background jobs and CPU% samples live in memory.
    args = [py, "-m", "gunicorn", "--bind", bind, "--workers", "1", "--threads", str(threads),
            "--worker-class", "gthread", "--timeout", "0", "--graceful-timeout", "10",
            "--access-logfile", "-", "--error-logfile", "-",
            "--chdir", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    if certfile and keyfile:
        args += ["--certfile", certfile, "--keyfile", keyfile]
        os.environ["VIRTDECK_SECURE_COOKIES"] = "1"
    args.append("virtdeck.app:app")
    sys.stderr.flush()
    os.execv(py, args)


if __name__ == "__main__":
    main()
