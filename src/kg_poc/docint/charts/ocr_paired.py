"""Chart data from OCR alone: pair each printed number with its label (the text under it, or to its left)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from kg_poc.docint.charts.ports import ChartReading
from kg_poc.docint.ocr.ports import OcrLine

_NUMBER = re.compile(r"^[-+]?\$?\d[\d,]*(\.\d+)?%?$")
_PAIR = re.compile(r"^(?P<label>[A-Za-z][\w &/.-]*?)\s*[:=]?\s+(?P<value>[-+]?\$?\d[\d,]*(\.\d+)?%?)$")


def _value(text: str) -> float:
    """Parse a number from OCR text."""
    return float(text.replace(",", "").replace("$", "").replace("%", ""))


def _center(line: OcrLine) -> float:
    """Return the horizontal center of a text line."""
    return (line.box[0] + line.box[2]) / 2


class OcrPairedChart:
    """Handles bar charts with value labels (label below the number) and 'EU 4.5' style lines. Needs two points."""

    name = "ocr-paired"

    def __init__(self, min_points: int = 2, x_tolerance: float = 0.08) -> None:
        """Create the OCR paired chart."""
        self._min = min_points
        self._tol = x_tolerance

    def interpret(self, png: bytes, lines: Sequence[OcrLine]) -> ChartReading | None:  # noqa: ARG002
        """Read the chart in the image into structured data, or return None."""
        points: list[tuple[str, float, float]] = []
        numbers = [n for n in lines if _NUMBER.match(n.text.strip())]
        labels = [t for t in lines if not _NUMBER.match(t.text.strip())]
        for number in numbers:
            below = [
                t for t in labels if t.box[1] >= number.box[3] - 0.01 and abs(_center(t) - _center(number)) <= self._tol
            ]
            left = [
                t
                for t in labels
                if abs((t.box[1] + t.box[3]) / 2 - (number.box[1] + number.box[3]) / 2) < 0.03
                and t.box[2] <= number.box[0] + 0.01
            ]
            pick = min(below, key=lambda t: t.box[1] - number.box[3]) if below else None
            if pick is None and left:
                pick = max(left, key=lambda t: t.box[2])
            if pick is not None:
                points.append((pick.text.strip(), _value(number.text.strip()), min(number.confidence, pick.confidence)))
        for line in lines:
            m = _PAIR.match(line.text.strip())
            if m and not any(p[0] == m["label"] for p in points):
                points.append((m["label"], _value(m["value"]), line.confidence))
        if len(points) < self._min:
            return None
        points.sort(key=lambda p: next((_center(t) for t in labels if t.text.strip() == p[0]), 0.0))
        confidence = round(min(p[2] for p in points), 3)
        return ChartReading(
            tuple((label, value) for label, value, _ in points),
            "Chart read from the picture by pairing printed numbers with their labels; check against the image.",
            confidence,
            self.name,
        )
