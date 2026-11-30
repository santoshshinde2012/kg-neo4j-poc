"""The OCR engine used when none is installed: it says so instead of returning empty text."""

from __future__ import annotations

from kg_poc.docint.ocr.ports import OcrLine, OcrUnavailableError


class NoOcr:
    """Used when no engine is installed or KG_OCR is none."""

    name = "none"

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""
        return False

    def read(self, png: bytes) -> list[OcrLine]:  # noqa: ARG002
        """Read the text lines in a PNG image."""
        raise OcrUnavailableError("no OCR engine is available (install tesseract, or use macOS Vision; see KG_OCR)")
