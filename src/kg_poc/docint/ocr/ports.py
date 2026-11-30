"""The OCR interface: a picture goes in, lines of text with a confidence and a box come out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from kg_poc.docint.model import Box


class OcrUnavailableError(Exception):
    """No OCR engine can run here. Callers keep the picture, say so, and send the page to review."""


@dataclass(frozen=True, slots=True)
class OcrLine:
    """One line of recognized text with its box and confidence."""

    text: str
    confidence: float  # 0 to 1
    box: Box  # fractions of the picture: left, top, right, bottom


class OcrEngine(Protocol):
    """Port for the OCR engine."""

    name: str

    def available(self) -> bool:
        """Return whether this tool can run on this machine."""

    def read(self, png: bytes) -> list[OcrLine]:
        """Read the text lines in a PNG image."""
