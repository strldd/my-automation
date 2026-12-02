"""Small pieces shared by the libvirt wrapper modules (virt, usb)."""
from __future__ import annotations

SCOPES = ("auto", "both", "live", "config")


class VirtError(Exception):
    """An error that is safe to show to the user.

    ``code`` is an optional machine-readable hint the UI can act on, e.g.
    ``tray_locked`` (offer "Force eject") or ``usb_busy`` (offer "Take it").
    """

    def __init__(self, message: str = "", code: str | None = None):
        super().__init__(message)
        self.code = code


def resolve_scope(scope: str | None, active: bool, persistent: bool) -> tuple[bool, bool]:
    """Decide whether a device change applies to the running guest, to the saved
    configuration, or both. Returns ``(live, config)``.

    auto / both   whatever exists: running → live, defined → config (so a running,
                  defined machine gets both, a stopped one only its configuration)
    live          the running guest only; the saved configuration is untouched, so
                  the change is undone at the next start
    config        the saved configuration only; takes effect at the next start
    """
    scope = scope or "auto"
    if scope not in SCOPES:
        raise VirtError(f"Unknown scope '{scope}'")
    if scope in ("auto", "both"):
        live, config = active, persistent
    elif scope == "live":
        if not active:
            raise VirtError("The machine isn't running, so there is nothing to change right now. "
                            "Choose “after restart” instead.")
        live, config = True, False
    else:
        if not persistent:
            raise VirtError("This machine is transient (not defined), so it has no saved configuration to change.")
        live, config = False, True
    if not (live or config):
        raise VirtError("Nothing to change: the machine is neither running nor defined.")
    return live, config
