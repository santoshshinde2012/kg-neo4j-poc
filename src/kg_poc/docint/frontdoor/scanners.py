"""Malware scanning behind one small port.

ClamAV is used when it is installed; otherwise the local signature check (see checks.py) is the only filter, and the
stub scanner is a safe default for tests.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

Run = Callable[[Sequence[str]], tuple[int, str]]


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


def _run(argv: Sequence[str]) -> tuple[int, str]:
    """Run a command and return its exit code and output."""
    done = subprocess.run(list(argv), capture_output=True, text=True, timeout=120, check=False)  # noqa: S603
    return done.returncode, done.stdout + done.stderr


class ClamAvScanner:
    """clamscan exits 0 clean, 1 infected, 2 error. An error holds the file: unscanned is not the same as clean."""

    name = "clamav"

    def __init__(self, program: str = "clamscan", run: Run = _run) -> None:
        """Create the clam av scanner."""
        self._program = program
        self._run = run

    def scan(self, path: Path) -> ScanVerdict:
        """Scan the file and return the verdict."""
        try:
            code, output = self._run([self._program, "--no-summary", "--stdout", str(path)])
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ScanVerdict(False, f"scanner could not run: {exc.__class__.__name__}", scanned=False)
        if code == 0:
            return ScanVerdict(True)
        if code == 1:
            line = output.strip().splitlines()[0] if output.strip() else ""
            signature = line.rsplit(":", 1)[-1].replace("FOUND", "").strip() or "a virus signature"
            return ScanVerdict(False, signature)
        return ScanVerdict(False, f"scanner error (exit {code})", scanned=False)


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


def clamav_available(which: Callable[[str], str | None] = shutil.which) -> bool:
    """Return whether the ClamAV scanner is installed."""
    return which("clamscan") is not None


def clamav_ready(which: Callable[[str], str | None] = shutil.which, run: Run = _run) -> bool:
    """Installed and able to scan: a clamscan with no signature database exits 2 on every file (run freshclam)."""
    if not clamav_available(which):
        return False
    with tempfile.TemporaryDirectory(prefix="kgclam-") as scratch:
        probe = Path(scratch) / "probe.txt"
        probe.write_text("probe")
        try:
            code, _ = run(["clamscan", "--no-summary", "--stdout", str(probe)])
        except (OSError, subprocess.TimeoutExpired):
            return False
    return code == 0
