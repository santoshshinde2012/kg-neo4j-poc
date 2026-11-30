"""Old Office files (.doc, .xls, .ppt) are converted to their modern form and read by the reader for that form.

A converter is a small port. macOS ships ``textutil``, which converts .doc; LibreOffice converts all three. A type is
registered only when one of its converters is installed; otherwise the file goes to review with a hint, as before.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from kg_poc.docint.model import ReadResult
from kg_poc.docint.ports import BlockReader

Run = Callable[[Sequence[str]], int]
MODERN = {"doc": "docx", "xls": "xlsx", "ppt": "pptx"}


def _run(argv: Sequence[str]) -> int:
    """Run a conversion command and return its exit code."""
    return subprocess.run(list(argv), capture_output=True, timeout=120, check=False).returncode  # noqa: S603


class Converter(Protocol):
    """Port for the converter."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    @property
    def handles(self) -> frozenset[str]:
        """The legacy types it can convert, such as ``doc``."""
        ...

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""

    def convert(self, source: Path, folder: Path, target: str) -> Path | None:
        """The converted file inside ``folder``, or None when the conversion failed."""
        ...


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


class ConvertedReader:
    """Reads a legacy file by converting it first. The warning says it was converted, so a person knows."""

    def __init__(self, legacy: str, modern: BlockReader, converters: Sequence[Converter]) -> None:
        """Create the converted reader."""
        self.name = f"{legacy}-via-{modern.name}"
        self.file_types = frozenset({legacy})
        self._legacy = legacy
        self._modern = modern
        self._converters = tuple(converters)

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        target = MODERN[self._legacy]
        with tempfile.TemporaryDirectory(prefix="kgconv-") as scratch:
            for converter in self._converters:
                converted = converter.convert(path, Path(scratch), target)
                if converted is not None:
                    inner = self._modern.read(converted)
                    note = f"converted from .{self._legacy} with {converter.name}; formatting may differ"
                    return ReadResult(inner.blocks, (*inner.warnings, note))
        return ReadResult((), (f"the .{self._legacy} file could not be converted to .{target}",))


def legacy_readers(modern: Sequence[BlockReader], converters: Sequence[Converter]) -> list[BlockReader]:
    """One reader per legacy type that at least one installed converter can handle."""
    by_type = {t: r for r in modern for t in r.file_types}
    out: list[BlockReader] = []
    for legacy, target in MODERN.items():
        usable = [c for c in converters if legacy in c.handles and c.available()]
        if usable and target in by_type:
            out.append(ConvertedReader(legacy, by_type[target], usable))
    return out
