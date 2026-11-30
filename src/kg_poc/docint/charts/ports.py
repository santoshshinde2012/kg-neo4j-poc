"""The port a chart interpreter implements: a picture in, labeled data points out."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from kg_poc.docint.ocr.ports import OcrLine


@dataclass(frozen=True, slots=True)
class ChartReading:
    """The title, labels and values read from one chart."""

    points: tuple[tuple[str, float], ...]
    caption: str
    confidence: float  # 0 to 1
    method: str


class ChartInterpreter(Protocol):
    """Reads one picture. Returns None when this method cannot tell, so the next method gets a turn."""

    name: str

    def interpret(self, png: bytes, lines: Sequence[OcrLine]) -> ChartReading | None:
        """Read the chart in the image into structured data, or return None."""
