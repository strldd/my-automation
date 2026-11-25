"""Set the VirtDeck admin username/password in the config file.

Usage: virtdeck-passwd [username]
"""
from __future__ import annotations

import getpass
import os
import re
import secrets
import sys

from werkzeug.security import generate_password_hash


def set_key(text: str, key: str, value: str) -> str:
    line = f'{key}="{value}"'
    if re.search(rf"^\s*#?\s*{key}\s*=.*$", text, flags=re.M):
        return re.sub(rf"^\s*#?\s*{key}\s*=.*$", lambda _: line, text, count=1, flags=re.M)
    return text.rstrip("\n") + "\n" + line + "\n"


def main() -> int:
    path = os.environ.get("VIRTDECK_CONFIG", "/etc/virtdeck/virtdeck.conf")
    user = sys.argv[1] if len(sys.argv) > 1 else (input("Username [admin]: ").strip() or "admin")
    pw = os.environ.get("VIRTDECK_NEW_PASSWORD") or getpass.getpass("New password: ")
    if not os.environ.get("VIRTDECK_NEW_PASSWORD") and pw != getpass.getpass("Repeat password: "):
        print("Passwords do not match", file=sys.stderr)
        return 1
    if len(pw) < 8:
        print("Password must be at least 8 characters", file=sys.stderr)
        return 1
    text = open(path).read() if os.path.exists(path) else ""
    text = set_key(text, "USERNAME", user)
    text = set_key(text, "PASSWORD_HASH", generate_password_hash(pw))
    if not re.search(r'^SECRET_KEY="?[0-9a-f]{16,}', text, flags=re.M):
        text = set_key(text, "SECRET_KEY", secrets.token_hex(32))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    print(f"Saved credentials for '{user}' to {path}. Restart virtdeck to apply.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
