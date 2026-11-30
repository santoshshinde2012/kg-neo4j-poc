"""Pictures and scans become blocks.

Pictures and scans become blocks: text through an OCR engine, numbers through a chart interpreter, always with a
confidence, and always with a clear warning when a picture could not be read.
"""

from __future__ import annotations

from kg_poc.docint.charts.ports import ChartInterpreter
from kg_poc.docint.model import Block, BlockKind, Box
from kg_poc.docint.ocr.ports import OcrEngine, OcrLine, OcrUnavailableError

WEAK_SCAN = 0.6  # below this mean confidence a page is flagged for review
_TEXT_WORDS = 15  # an image file with this many words is a page of text, not a picture


def _words(lines: list[OcrLine]) -> int:
    """Count the words in the lines."""
    return sum(len(line.text.split()) for line in lines)


def _union(boxes: list[Box]) -> Box:
    """Return the box that covers all the boxes."""
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _place(inner: Box, outer: Box | None) -> Box:
    """A box inside a picture, expressed as a box on the page the picture sits on."""
    if outer is None:
        return inner
    w, h = outer[2] - outer[0], outer[3] - outer[1]
    return (
        round(outer[0] + inner[0] * w, 4),
        round(outer[1] + inner[1] * h, 4),
        round(outer[0] + inner[2] * w, 4),
        round(outer[1] + inner[3] * h, 4),
    )


class PictureReader:
    """Reader for picture files."""

    def __init__(self, ocr: OcrEngine, charts: ChartInterpreter, parser: str = "picture") -> None:
        """Create the picture reader."""
        self._ocr = ocr
        self._charts = charts
        self._parser = parser

    def picture(self, png: bytes, page: int, box: Box | None, label: str) -> tuple[list[Block], list[str]]:
        """A picture inside a page: a chart gives data points, anything else a description and the text found in it."""
        try:
            lines = self._ocr.read(png)
        except OcrUnavailableError as exc:
            note = f"{label}: kept as a picture, text and numbers not read ({exc})"
            return [self._figure(f"{label} (not read)", page, box, ())], [note]
        reading = self._charts.interpret(png, lines)
        if reading is not None:
            block = self._figure(reading.caption, page, box, reading.points, reading.confidence)
            warnings = (
                [f"{label}: chart data has confidence {reading.confidence:.2f}"] if reading.confidence < 0.7 else []
            )
            return [block], warnings
        text = " ".join(line.text for line in lines)
        quality = round(sum(line.confidence for line in lines) / len(lines), 3) if lines else None
        caption = f"{label}. Text in the picture: {text}" if text else f"{label}. No text found in it."
        return [self._figure(caption, page, box, (), quality)], []

    def scan(self, png: bytes, page: int, box: Box | None = None) -> tuple[list[Block], list[str]]:
        """A whole page that is a picture: its text becomes paragraphs with the OCR confidence on each."""
        try:
            lines = self._ocr.read(png)
        except OcrUnavailableError as exc:
            return [], [f"page {page} is a scan and could not be read ({exc})"]
        if not lines:
            return [], [f"page {page} is a scan and no text was found"]
        blocks = [
            Block(
                BlockKind.PARAGRAPH,
                text,
                page=page,
                box=_place(_union([ln.box for ln in group]), box),
                quality=round(sum(ln.confidence for ln in group) / len(group), 3),
                parser=f"{self._parser}-scan",
            )
            for group in _paragraphs(lines)
            if (text := " ".join(ln.text for ln in group).strip())
        ]
        mean = sum(ln.confidence for ln in lines) / len(lines)
        warnings = (
            [f"page {page} is a weak scan (confidence {mean:.2f}); check it against the page image"]
            if mean < WEAK_SCAN
            else []
        )
        return blocks, warnings

    def image_file(self, png: bytes) -> tuple[list[Block], list[str]]:
        """A file that is one picture: a page of text when it has enough words, otherwise a picture."""
        try:
            lines = self._ocr.read(png)
        except OcrUnavailableError as exc:
            return [self._figure("Image (not read)", 1, None, ())], [f"image kept as a picture, not read ({exc})"]
        if _words(lines) >= _TEXT_WORDS and self._charts.interpret(png, lines) is None:
            return self.scan(png, 1)
        return self.picture(png, 1, None, "Image")

    def _figure(
        self,
        caption: str,
        page: int,
        box: Box | None,
        points: tuple[tuple[str, float], ...],
        quality: float | None = None,
    ) -> Block:
        """Build a figure block from a picture and its text."""
        return Block(
            BlockKind.FIGURE,
            "",
            page=page,
            box=box,
            points=points,
            caption=caption,
            quality=quality,
            parser=self._parser,
        )


def _paragraphs(lines: list[OcrLine]) -> list[list[OcrLine]]:
    """Group OCR lines into paragraphs."""
    groups: list[list[OcrLine]] = []
    for line in lines:
        if groups:
            prev = groups[-1][-1]
            height = max(prev.box[3] - prev.box[1], 0.005)
            if line.box[1] - prev.box[3] <= 0.9 * height:
                groups[-1].append(line)
                continue
        groups.append([line])
    return groups
