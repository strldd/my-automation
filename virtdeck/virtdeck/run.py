"""Service entry point: reads the config, drops privileges, execs gunicorn.

Used by every init flavour (OpenRC, runit, s6, dinit) so they all behave the same:
    /opt/virtdeck/venv/bin/python -m virtdeck.run
"""
from __future__ import annotations

import grp
import os
import pwd
import sys

from .app import load_config


def drop_privileges(user: str) -> None:
    if os.geteuid() != 0 or not user or user == "root":
        return
    pw = pwd.getpwnam(user)
    os.initgroups(user, pw.pw_gid)  # picks up supplementary groups, e.g. libvirt
    os.setgid(pw.pw_gid)
    os.setuid(pw.pw_uid)
    os.environ["HOME"] = pw.pw_dir or "/"
    os.environ["USER"] = user


def main() -> None:
    cfg = load_config()
    bind = cfg.get("BIND", "0.0.0.0:8080")
    threads = cfg.get("THREADS", "32")
    user = cfg.get("RUN_AS", "virtdeck")
    certfile, keyfile = cfg.get("CERTFILE"), cfg.get("KEYFILE")

    if os.geteuid() == 0 and cfg.get("HOSTNET", "1") == "1":
        # Root helper for host network changes; dies with the web app (PR_SET_PDEATHSIG).
        pid = os.fork()
        if pid == 0:
            from . import netd
            try:
                netd.run_child(user)
            finally:
                os._exit(1)

    drop_privileges(user)
    try:
        groups = [grp.getgrgid(g).gr_name for g in os.getgroups()]
    except KeyError:
        groups = []
    sys.stderr.write(f"virtdeck: starting on {bind} as {pwd.getpwuid(os.getuid()).pw_name} groups={groups}\n")

    gunicorn = os.path.join(os.path.dirname(sys.executable), "gunicorn")
    # One worker on purpose: background jobs and CPU% samples live in memory.
    args = [gunicorn, "--bind", bind, "--workers", "1", "--threads", str(threads),
            "--worker-class", "gthread", "--timeout", "0", "--graceful-timeout", "10",
            "--access-logfile", "-", "--error-logfile", "-",
            "--chdir", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    if certfile and keyfile:
        args += ["--certfile", certfile, "--keyfile", keyfile]
        os.environ["VIRTDECK_SECURE_COOKIES"] = "1"
    args.append("virtdeck.app:app")
    os.execv(gunicorn, args)


if __name__ == "__main__":
    main()
