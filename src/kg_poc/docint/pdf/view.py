"""A page seen as positioned text lines and pictures, in page units with the origin at the top left."""

from __future__ import annotations

import io
import statistics
from dataclasses import dataclass, field
from typing import Any

from pypdf import PageObject
from pypdf.generic import ContentStream
from pypdf.generic._font import Font

from kg_poc.docint.model import Box

_CHAR_WIDTH = 0.5  # average character width as a fraction of the font size


def _unit(value: float) -> float:
    """Convert a coordinate to points."""
    return round(min(max(value, 0.0), 1.0), 4)


@dataclass(slots=True)
class Span:
    """A run of text with its position and font."""

    text: str
    left: float
    top: float
    size: float
    bold: bool
    width: float = 0.0  # measured with the font's own character widths when the font allows it

    @property
    def right(self) -> float:
        """Return the right edge."""
        return self.left + (self.width or len(self.text) * self.size * _CHAR_WIDTH)


@dataclass(slots=True)
class Line:
    """A line of text on a page with its position and font."""

    spans: list[Span]
    claimed: bool = False
    role: str = ""  # header, footer or empty

    @property
    def top(self) -> float:
        """Return the top edge."""
        return min(s.top for s in self.spans)

    @property
    def size(self) -> float:
        """Return the font size."""
        return max(s.size for s in self.spans)

    @property
    def left(self) -> float:
        """Return the left edge."""
        return min(s.left for s in self.spans)

    @property
    def right(self) -> float:
        """Return the right edge."""
        return max(s.right for s in self.spans)

    @property
    def bold(self) -> bool:
        """Return whether the line is bold."""
        return all(s.bold for s in self.spans)

    @property
    def text(self) -> str:
        """Return the line's text."""
        return " ".join(c[0] for c in self.cells())

    def cells(self) -> list[tuple[str, float]]:
        """Pieces of the line separated by a visible gap, with where each starts. A gap is wider than 1.5 em."""
        out: list[list[Any]] = []
        for s in sorted(self.spans, key=lambda s: s.left):
            if out and s.left - out[-1][2] <= 1.5 * s.size:
                out[-1][0] += (" " if s.left - out[-1][2] > 0.15 * s.size else "") + s.text
                out[-1][2] = s.right
            else:
                out.append([s.text, s.left, s.right])
        return [(c[0], c[1]) for c in out]


@dataclass(slots=True)
class PictureRef:
    """A picture on a page with its position."""

    name: str
    left: float
    top: float
    right: float
    bottom: float
    data: bytes = b""
    width_px: int = 0
    height_px: int = 0


@dataclass(slots=True)
class PageView:
    """One PDF page as lines, spans and pictures that the extractors share."""

    number: int
    width: float
    height: float
    lines: list[Line]
    pictures: list[PictureRef]
    page: PageObject
    warnings: list[str] = field(default_factory=list)
    claimed_pictures: set[str] = field(default_factory=set)

    def box(self, left: float, top: float, right: float, bottom: float) -> Box:
        """Build a bounding box from its edges."""
        w, h = self.width or 1.0, self.height or 1.0
        return (_unit(left / w), _unit(top / h), _unit(right / w), _unit(bottom / h))

    def line_box(self, lines: list[Line]) -> Box:
        """Return the box that holds the lines."""
        return self.box(
            min(ln.left for ln in lines),
            min(ln.top for ln in lines),
            max(ln.right for ln in lines),
            max(ln.top + ln.size for ln in lines),
        )

    def free_lines(self) -> list[Line]:
        """Return the lines that are not part of a table or form."""
        return [ln for ln in self.lines if not ln.claimed]

    @property
    def text_chars(self) -> int:
        """Return the number of text characters on the page."""
        return sum(len(ln.text) for ln in self.lines)

    @property
    def body_size(self) -> float:
        """Return the most common font size, taken as the body text size."""
        sizes = [ln.size for ln in self.free_lines() for _ in ln.text]
        return statistics.mode(round(s, 1) for s in sizes) if sizes else 11.0


def _measure(font: Any, text: str, size: float) -> float:
    """Width in page units from the font's character widths; 0 when the font cannot say."""
    try:
        return float(Font.from_font_resource(font).get_text_width(text)) / 1000 * size
    except Exception:  # noqa: BLE001 - pypdf raises many types for odd fonts; a missing width only skips a hint
        return 0.0


def _spans(page: PageObject, height: float) -> list[Span]:
    """Read the text spans of a page."""
    spans: list[Span] = []

    def visit(text: str, cm: list[float], tm: list[float], font: Any, size: float) -> None:
        if not text.strip():
            return
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
        scale = abs(tm[3] * cm[3]) or 1.0
        name = str(font.get("/BaseFont", "")) if font else ""
        clean = text.strip()
        width = _measure(font, clean, size * scale) if font else 0.0
        spans.append(Span(clean, x, height - y - size * scale, size * scale, "bold" in name.lower(), width))

    page.extract_text(visitor_text=visit)
    return spans


def _lines(spans: list[Span]) -> list[Line]:
    """Group spans into lines."""
    lines: list[Line] = []
    for s in sorted(spans, key=lambda s: (s.top, s.left)):
        if lines and abs(lines[-1].top - s.top) <= 0.4 * max(s.size, lines[-1].size):
            lines[-1].spans.append(s)
        else:
            lines.append(Line([s]))
    return lines


def _pictures(page: PageObject, reader: Any, height: float) -> list[PictureRef]:
    """Find the pictures on a page."""
    resources = page.get("/Resources")
    xobjects = resources.get_object().get("/XObject") if resources is not None else None
    if xobjects is None:
        return []
    images = {i.name.rsplit(".", 1)[0]: i for i in page.images}
    stack: list[list[float]] = []
    ctm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    found: list[PictureRef] = []
    content = page.get_contents()
    if content is None:
        return []
    for operands, op in ContentStream(content, reader).operations:
        if op == b"q":
            stack.append(ctm)
        elif op == b"Q" and stack:
            ctm = stack.pop()
        elif op == b"cm":
            a, b, c, d, e, f = (float(x) for x in operands)
            ctm = [
                a * ctm[0] + b * ctm[2], a * ctm[1] + b * ctm[3],
                c * ctm[0] + d * ctm[2], c * ctm[1] + d * ctm[3],
                e * ctm[0] + f * ctm[2] + ctm[4], e * ctm[1] + f * ctm[3] + ctm[5],
            ]  # fmt: skip
        elif op == b"Do":
            name = str(operands[0]).lstrip("/")
            picture = images[name].image if name in images else None
            if picture is not None and xobjects.get(f"/{name}") is not None:
                buf = io.BytesIO()
                picture.convert("RGB").save(buf, "PNG")
                width, height_px = picture.size
                found.append(
                    PictureRef(
                        name,
                        ctm[4],
                        height - (ctm[5] + ctm[3]),
                        ctm[4] + ctm[0],
                        height - ctm[5],
                        buf.getvalue(),
                        width,
                        height_px,
                    )
                )
    return found


def load_page(page: PageObject, number: int, reader: Any) -> PageView:
    """Read one page into a view of its lines, spans and pictures."""
    width, height = float(page.mediabox.width), float(page.mediabox.height)
    return PageView(number, width, height, _lines(_spans(page, height)), _pictures(page, reader, height), page)
