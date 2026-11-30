"""Headers, footers and page numbers.

Headers, footers and page numbers: lines at the top or bottom edge that repeat across pages go to document metadata,
not into the text that gets searched.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence

from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.pdf.view import Line, PageView

_EDGE = 0.07  # the top and bottom 7 percent of the page
_PAGE_NUMBER = re.compile(r"^(page\s*)?\d+(\s*(of|/)\s*\d+)?$", re.IGNORECASE)


def _key(line: Line) -> str:
    """Normalize a line so repeated headers and footers match."""
    return re.sub(r"\d+", "#", line.text.strip().lower())


def _edge(view: PageView, line: Line) -> str:
    """Return whether the line sits at the top or bottom edge of the page."""
    if line.top < view.height * _EDGE:
        return "header"
    if line.top + line.size > view.height * (1 - _EDGE):
        return "footer"
    return ""


def mark_furniture(views: Sequence[PageView]) -> None:
    """Marks repeating edge lines as claimed with a role. A page number alone counts even on a one-page file."""
    seen = Counter((_edge(v, ln), _key(ln)) for v in views for ln in v.lines if _edge(v, ln))
    for view in views:
        for line in view.lines:
            edge = _edge(view, line)
            if edge and (seen[(edge, _key(line))] >= 2 or _PAGE_NUMBER.match(line.text.strip())):
                line.claimed = True
                line.role = edge


class FurnitureExtractor:
    """Extracts repeated headers, footers and page numbers from a PDF page."""

    name = "header-footer"

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
        out = []
        for line in view.lines:
            if line.role:
                kind = BlockKind.HEADER if line.role == "header" else BlockKind.FOOTER
                out.append(Block(kind, line.text, page=view.number, box=view.line_box([line]), parser="pdf"))
        return out
