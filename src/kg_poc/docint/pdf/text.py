"""Running text: headings from font size and weight, paragraphs, lists, and the reading order of two-column pages."""

from __future__ import annotations

import re

from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.pdf.view import Line, PageView

_BULLET = re.compile(r"^([-\u2022*]|\d+[.)])\s+")
_HEADING_RATIO = 1.12
_H2_RATIO = 1.25
_H1_RATIO = 1.6
_PARAGRAPH_GAP_EM = 1.6
_MIN_COLUMN_CHARS = 15


def _gutter(view: PageView, lines: list[Line]) -> float | None:
    """The x position between two text columns, or None when the page has one column."""
    if len(lines) < 6:
        return None
    mid = view.width / 2
    margin = 0.05 * view.width
    left = [ln for ln in lines if ln.right <= mid + margin]
    right = [ln for ln in lines if ln.left >= mid - margin]
    crossing = len(lines) - len(left) - len(right)
    if crossing > 0.15 * len(lines) or len(left) < 0.3 * len(lines) or len(right) < 0.3 * len(lines):
        return None
    return (max(ln.right for ln in left) + min(ln.left for ln in right)) / 2


def split_columns(view: PageView, lines: list[Line]) -> list[Line]:
    """Text of two columns shares baselines, so a line may hold a piece of each column.

    When at least three lines do, cut every line at the middle of the page so each column can be read on its own.
    """
    mid = view.width / 2
    both = [
        ln
        for ln in lines
        if any(s.left < mid and len(s.text) >= _MIN_COLUMN_CHARS for s in ln.spans)
        and any(s.left >= mid and len(s.text) >= _MIN_COLUMN_CHARS for s in ln.spans)
    ]
    if len(both) < 3:
        return lines
    out: list[Line] = []
    for ln in lines:
        left = [s for s in ln.spans if s.left < mid]
        right = [s for s in ln.spans if s.left >= mid]
        out.extend(Line(group) for group in (left, right) if group)
    return out


def reading_order(view: PageView, lines: list[Line]) -> list[Line]:
    """Left column then right column inside each band between full-width lines; otherwise top to bottom."""
    ordered = sorted(lines, key=lambda ln: (ln.top, ln.left))
    gutter = _gutter(view, ordered)
    if gutter is None:
        return ordered
    out: list[Line] = []
    band: list[Line] = []

    def flush() -> None:
        out.extend([ln for ln in band if ln.left < gutter] + [ln for ln in band if ln.left >= gutter])
        band.clear()

    for line in ordered:
        if line.left < gutter < line.right:
            flush()
            out.append(line)
        else:
            band.append(line)
    flush()
    return out


def _heading_level(line: Line, body: float) -> int:
    """1 to 3 from the font size against the body text (the same on every page); 0 when the line is not a heading.

    A short bold line at body size is a level 3 heading.
    """
    ratio = line.size / body
    if ratio >= _H1_RATIO:
        return 1
    if ratio >= _H2_RATIO:
        return 2
    if ratio >= _HEADING_RATIO:
        return 3
    return 3 if line.bold and len(line.text) < 80 and not line.text.endswith(".") and ratio >= 0.99 else 0


class TextExtractor:
    """Extracts headings and paragraphs from a PDF page."""

    name = "text"

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
        lines = reading_order(view, split_columns(view, view.free_lines()))
        body = view.body_size
        blocks: list[Block] = []
        group: list[Line] = []

        def flush() -> None:
            if group:
                text = " ".join(ln.text for ln in group)
                blocks.append(
                    Block(BlockKind.PARAGRAPH, text, page=view.number, box=view.line_box(group), parser="pdf")
                )
                group.clear()

        items: list[Line] = []

        def flush_list() -> None:
            if items:
                text = "\n".join(f"- {_BULLET.sub('', ln.text)}" for ln in items)
                blocks.append(Block(BlockKind.LIST, text, page=view.number, box=view.line_box(items), parser="pdf"))
                items.clear()

        for line in lines:
            line.claimed = True
            level = _heading_level(line, body)
            if level and len(line.text) < 160:
                flush()
                flush_list()
                blocks.append(
                    Block(
                        BlockKind.HEADING,
                        line.text,
                        page=view.number,
                        box=view.line_box([line]),
                        level=level,
                        parser="pdf",
                    )
                )
            elif _BULLET.match(line.text):
                flush()
                items.append(line)
            else:
                flush_list()
                if group and line.top - group[-1].top > _PARAGRAPH_GAP_EM * group[-1].size:
                    flush()
                group.append(line)
        flush()
        flush_list()
        return blocks
