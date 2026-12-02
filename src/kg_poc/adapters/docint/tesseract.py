"""Tesseract through its command line, reading the TSV output."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from kg_poc.docint.ocr.ports import OcrLine, OcrUnavailableError

_TIMEOUT_S = 120


def parse_tsv(tsv: str, width: int, height: int) -> list[OcrLine]:
    """Words become lines (one per block, paragraph and line number) with the mean word confidence."""
    groups: dict[tuple[str, str, str], list[tuple[str, float, int, int, int, int]]] = {}
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) < 12 or f[0] != "5" or not f[11].strip():
            continue
        conf = float(f[10])
        if conf < 0:
            continue
        groups.setdefault((f[2], f[3], f[4]), []).append(
            (f[11].strip(), conf / 100, int(f[6]), int(f[7]), int(f[8]), int(f[9]))
        )
    lines = []
    for words in groups.values():
        left = min(w[2] for w in words)
        top = min(w[3] for w in words)
        right = max(w[2] + w[4] for w in words)
        bottom = max(w[3] + w[5] for w in words)
        lines.append(
            OcrLine(
                " ".join(w[0] for w in words),
                round(sum(w[1] for w in words) / len(words), 3),
                (left / width, top / height, right / width, bottom / height),
            )
        )
    return sorted(lines, key=lambda line: (line.box[1], line.box[0]))


class TesseractOcr:
    """OCR through the Tesseract program."""

    name = "tesseract"

    def __init__(self, binary: str | None = None) -> None:
        """Create the tesseract OCR."""
        self._binary = shutil.which("tesseract") if binary is None else (binary or None)

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""
        return self._binary is not None

    def read(self, png: bytes) -> list[OcrLine]:
        """Read the text lines in a PNG image."""
        if not self._binary:
            raise OcrUnavailableError("tesseract is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "page.png"
            path.write_bytes(png)
            with Image.open(path) as image:
                width, height = image.size
            try:
                done = subprocess.run(  # noqa: S603 - fixed argument list, no shell
                    [self._binary, str(path), "stdout", "tsv"],
                    capture_output=True,
                    text=True,
                    timeout=_TIMEOUT_S,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise OcrUnavailableError(f"tesseract timed out after {_TIMEOUT_S} seconds") from exc
        if done.returncode != 0:
            raise OcrUnavailableError(f"tesseract failed: {done.stderr.strip()[:200]}")
        return parse_tsv(done.stdout, width, height)
