"""The conversion tools for old Office files: macOS textutil and LibreOffice, run as child processes."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

Run = Callable[[Sequence[str]], int]


def _run(argv: Sequence[str]) -> int:
    """Run a conversion command and return its exit code."""
    return subprocess.run(list(argv), capture_output=True, timeout=120, check=False).returncode  # noqa: S603


class TextutilConverter:
    """Converts DOC to a modern format with macOS textutil."""

    name = "textutil"
    handles = frozenset({"doc"})

    def __init__(self, program: str = "textutil", run: Run = _run) -> None:
        """Create the textutil converter."""
        self._program = program
        self._run = run

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""
        return shutil.which(self._program) is not None

    def convert(self, source: Path, folder: Path, target: str) -> Path | None:
        """The converted file inside ``folder``, or None when the conversion failed."""
        out = folder / f"{source.stem}.{target}"
        try:
            code = self._run([self._program, "-convert", target, "-output", str(out), str(source)])
        except (OSError, subprocess.TimeoutExpired):
            return None
        return out if code == 0 and out.is_file() else None


class LibreOfficeConverter:
    """Converts DOC, XLS and PPT to a modern format with LibreOffice."""

    name = "libreoffice"
    handles = frozenset({"doc", "xls", "ppt"})

    def __init__(self, program: str = "soffice", run: Run = _run) -> None:
        """Create the LibreOffice converter."""
        self._program = program
        self._run = run

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""
        return shutil.which(self._program) is not None

    def convert(self, source: Path, folder: Path, target: str) -> Path | None:
        """The converted file inside ``folder``, or None when the conversion failed."""
        try:
            code = self._run(
                [self._program, "--headless", "--convert-to", target, "--outdir", str(folder), str(source)]
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        out = folder / f"{source.stem}.{target}"
        return out if code == 0 and out.is_file() else None
