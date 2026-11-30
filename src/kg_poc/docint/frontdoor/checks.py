"""Intake checks. Each looks at a file and either lets it through or gives the reason it must not be read."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Protocol

EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
_EXECUTABLE_MAGIC = (b"MZ", b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
_PDF_ACTIVE = (b"/JavaScript", b"/JS ", b"/Launch", b"/EmbeddedFile")
_ARCHIVE_TYPES = {"docx", "xlsx", "pptx", "odt", "ods", "odp", "epub", "zip"}


class IntakeCheck(Protocol):
    """Returns a reason to stop (the file goes to the review queue), or None to let the file through."""

    def check(self, path: Path, doc_type: str) -> str | None:
        """Return a reason to hold the file, or None when it passes."""


class SizeLimitCheck:
    """Holds back a file that is larger than the limit."""

    def __init__(self, max_bytes: int = 50 * 1024 * 1024) -> None:
        """Create the size limit check."""
        self._max = max_bytes

    def check(self, path: Path, doc_type: str) -> str | None:  # noqa: ARG002 - the limit is the same for every type
        """Return a reason to hold the file, or None when it passes."""
        size = path.stat().st_size
        return f"file is {size:,} bytes; the limit is {self._max:,}" if size > self._max else None


class MalwareSignatureCheck:
    """A local signature check: the antivirus test string, disguised executables, macros and active PDF content.

    It is a first filter, not a scanner. A deployment adds a real engine as another ``IntakeCheck``.
    """

    def check(self, path: Path, doc_type: str) -> str | None:
        """Return a reason to hold the file, or None when it passes."""
        data = path.read_bytes()[: 8 * 1024 * 1024]
        if EICAR in data:
            return "matches the EICAR antivirus test signature"
        if data.startswith(_EXECUTABLE_MAGIC):
            return "is an executable program, not a document"
        if doc_type == "pdf" and any(m in data for m in _PDF_ACTIVE):
            return "PDF contains active content (JavaScript, launch action or embedded file)"
        if doc_type in _ARCHIVE_TYPES:
            return self._archive(path)
        return None

    @staticmethod
    def _archive(path: Path) -> str | None:
        """Return a reason to hold the archive, or None when it is clean."""
        try:
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    lowered = name.lower()
                    if lowered.endswith("vbaproject.bin"):
                        return "contains macros (vbaProject.bin)"
                    if lowered.endswith((".exe", ".dll", ".bat", ".cmd", ".scr", ".js", ".vbs")):
                        return f"contains a program file ({name})"
        except (zipfile.BadZipFile, OSError):
            return None
        return None


class PasswordProtectionCheck:
    """Holds back a password-protected file, because it cannot be read."""

    def check(self, path: Path, doc_type: str) -> str | None:
        """Return a reason to hold the file, or None when it passes."""
        if doc_type == "encrypted":
            return "is password protected (encrypted Office file); the reader cannot open it without the password"
        if doc_type == "pdf" and b"/Encrypt" in path.read_bytes()[-4096:]:
            return "is password protected (encrypted PDF); the reader cannot open it without the password"
        if doc_type in _ARCHIVE_TYPES:
            try:
                with zipfile.ZipFile(path) as z:
                    if any(i.flag_bits & 0x1 for i in z.infolist()):
                        return "is password protected (encrypted archive entries)"
            except (zipfile.BadZipFile, OSError):
                return None
        return None
