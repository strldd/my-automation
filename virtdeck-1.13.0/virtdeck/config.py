"""Config loading without side effects (safe to import from the service launcher)."""
from __future__ import annotations

import os


def load_config() -> dict:
    cfg = {
        "LIBVIRT_URI": "qemu:///system",
        "USERNAME": "admin",
        "PASSWORD_HASH": "",
        "SECRET_KEY": "",
        "SECURE_COOKIES": "0",
        "BIND": "0.0.0.0:9090",
        "TLS": "self-signed",
        "TERMINAL": "login",     # web terminal: login (a console login prompt) or off
        "TOFU_BIN": "",          # path to the OpenTofu binary; default: `tofu` on PATH
        "K8S_DIR": "",           # Kubernetes cluster state; default /var/lib/virtdeck/k8s
    }
    path = os.environ.get("VIRTDECK_CONFIG", "/etc/virtdeck/virtdeck.conf")
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in list(cfg):
        if f"VIRTDECK_{k}" in os.environ:
            cfg[k] = os.environ[f"VIRTDECK_{k}"]
    return cfg
