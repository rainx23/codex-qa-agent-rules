"""Console encoding helpers shared by command-line entry points."""

from __future__ import annotations

import sys


def configure_utf8_console() -> None:
    """Use UTF-8 for writable standard streams when the runtime supports it."""
    for stream in (sys.stdout, sys.stderr):
        if stream is None or getattr(stream, "closed", False):
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, TypeError, ValueError):
            # StringIO, detached streams and host-managed streams may reject it.
            continue
