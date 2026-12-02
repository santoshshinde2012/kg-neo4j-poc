"""OCR with the macOS Vision framework, through a small Swift program compiled once into the temp folder."""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from kg_poc.docint.ocr.ports import OcrLine, OcrUnavailableError

_SCRIPT = Path(__file__).with_name("vision_ocr.swift")
_TIMEOUT_S = 300


def parse_json(output: str) -> list[OcrLine]:
    """Parse the helper's JSON output into OCR lines."""
    try:
        items = json.loads(output)
    except json.JSONDecodeError as exc:
        raise OcrUnavailableError(f"Vision returned something unreadable: {exc}") from exc
    lines = [
        OcrLine(
            str(i["text"]),
            round(float(i["confidence"]), 3),
            (float(i["left"]), float(i["top"]), float(i["right"]), float(i["bottom"])),
        )
        for i in items
        if str(i.get("text", "")).strip()
    ]
    return sorted(lines, key=lambda line: (round(line.box[1], 2), line.box[0]))


class AppleVisionOcr:
    """OCR through the Vision framework on macOS."""

    name = "apple-vision"

    def __init__(self) -> None:
        """Create the Apple Vision OCR."""
        self._swiftc = shutil.which("swiftc") if platform.system() == "Darwin" else None

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""
        return self._swiftc is not None and _SCRIPT.exists()

    def _program(self) -> Path:
        """Return the path of the compiled Vision helper, building it when needed."""
        digest = hashlib.sha256(_SCRIPT.read_bytes()).hexdigest()[:12]
        binary = Path(tempfile.gettempdir()) / f"kgpoc-vision-{digest}"
        if not binary.exists():
            try:
                built = subprocess.run(  # noqa: S603 - fixed argument list, no shell
                    [str(self._swiftc), "-O", str(_SCRIPT), "-o", str(binary)],
                    capture_output=True,
                    text=True,
                    timeout=_TIMEOUT_S,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise OcrUnavailableError(f"the Vision helper did not compile within {_TIMEOUT_S} seconds") from exc
            if built.returncode != 0:
                raise OcrUnavailableError(f"the Vision helper did not compile: {built.stderr.strip()[:200]}")
        return binary

    def read(self, png: bytes) -> list[OcrLine]:
        """Read the text lines in a PNG image."""
        if not self.available():
            raise OcrUnavailableError("macOS Vision needs a Mac with the Swift compiler")
        program = self._program()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "page.png"
            path.write_bytes(png)
            try:
                done = subprocess.run(  # noqa: S603 - the program was built from the script in this package
                    [str(program), str(path)], capture_output=True, text=True, timeout=_TIMEOUT_S, check=False
                )
            except subprocess.TimeoutExpired as exc:
                raise OcrUnavailableError(f"Vision OCR timed out after {_TIMEOUT_S} seconds") from exc
        if done.returncode != 0:
            raise OcrUnavailableError(f"Vision failed: {done.stderr.strip()[:200]}")
        return parse_json(done.stdout)
