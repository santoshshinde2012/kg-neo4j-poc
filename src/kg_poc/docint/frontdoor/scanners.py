"""Malware scanning behind one small port.

ClamAV is used when it is installed; otherwise the local signature check (see checks.py) is the only filter, and the
stub scanner is a safe default for tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ScanVerdict:
    """The result of a malware scan: clean or not, and why."""

    clean: bool
    detail: str = ""  # the signature name, or why the scan could not finish
    scanned: bool = True  # False when the scanner could not run


class MalwareScanner(Protocol):
    """Port for the malware scanner."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    def scan(self, path: Path) -> ScanVerdict:
        """Scan the file and return the verdict."""


class StubScanner:
    """Says clean for every file. It exists so the port is always filled; it never replaces a real scanner."""

    name = "stub"

    def scan(self, path: Path) -> ScanVerdict:  # noqa: ARG002
        """Scan the file and return the verdict."""
        return ScanVerdict(True, "stub scanner: nothing was scanned", scanned=False)


class ScannerCheck:
    """Adapts a scanner to the front door's check port."""

    def __init__(self, scanner: MalwareScanner) -> None:
        """Create the scanner check."""
        self._scanner = scanner

    def check(self, path: Path, doc_type: str) -> str | None:  # noqa: ARG002
        """Return a reason to hold the file, or None when it passes."""
        verdict = self._scanner.scan(path)
        if verdict.clean:
            return None
        if not verdict.scanned:
            return f"{self._scanner.name}: {verdict.detail}; the file is held until it can be scanned"
        return f"{self._scanner.name}: malware found ({verdict.detail})"
