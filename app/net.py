from __future__ import annotations

import ssl

_context: ssl.SSLContext | None = None


def ssl_context() -> ssl.SSLContext:
    """Client context that trusts both the OS store and certifi roots.

    Frozen builds rely on the Windows store, which can be incomplete on some
    machines (old root updates, HTTPS inspection, VPN); certifi adds the public
    roots without disabling verification.
    """
    global _context
    if _context is None:
        ctx = ssl.create_default_context()
        try:
            import certifi

            ctx.load_verify_locations(cafile=certifi.where())
        except (ImportError, OSError, ssl.SSLError):
            pass
        _context = ctx
    return _context
