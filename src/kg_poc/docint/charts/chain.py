"""Tries several chart interpreters in order and keeps the first result it can trust."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from kg_poc.docint.charts.ports import ChartInterpreter, ChartReading
from kg_poc.docint.ocr.ports import OcrLine


class ChartChain:
    """Tries each interpreter in order; the first that returns a reading wins."""

    name = "chart-chain"

    def __init__(self, interpreters: Iterable[ChartInterpreter]) -> None:
        """Create the chart chain."""
        self._interpreters = tuple(interpreters)

    def interpret(self, png: bytes, lines: Sequence[OcrLine]) -> ChartReading | None:
        """Read the chart in the image into structured data, or return None."""
        for interpreter in self._interpreters:
            reading = interpreter.interpret(png, lines)
            if reading is not None:
                return reading
        return None
