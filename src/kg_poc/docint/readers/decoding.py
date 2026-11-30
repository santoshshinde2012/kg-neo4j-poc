"""Read text files whose encoding is not declared: byte-order marks first, then UTF-8, then Windows-1252."""

from __future__ import annotations

from pathlib import Path


def read_text(path: Path) -> str:
    """Read a text file, detecting its encoding."""
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")
