"""ClamAV, run as a child process: the concrete scanner behind the ``MalwareScanner`` port."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from kg_poc.docint.frontdoor.scanners import ScanVerdict

Run = Callable[[Sequence[str]], tuple[int, str]]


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
