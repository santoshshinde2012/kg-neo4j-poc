"""Tables in a text layer: consecutive lines whose pieces start in the same columns.

Cells that wrap onto a second line, or tables drawn only with ruled lines and no aligned text, are not found; that
is listed in the support matrix.
"""

from __future__ import annotations

from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.pdf.view import Line, PageView

_COLUMN_TOLERANCE = 6.0  # points
_MAX_GAP_EM = 3.0
_PROSE_CHARS = 30


def _place(line: Line, anchors: list[float]) -> list[str] | None:
    """Place a line's words into table columns, or return None when it does not fit."""
    row = [""] * len(anchors)
    for text, left in line.cells():
        nearest = min(range(len(anchors)), key=lambda i: abs(anchors[i] - left))
        if abs(anchors[nearest] - left) > _COLUMN_TOLERANCE or row[nearest]:
            return None
        row[nearest] = text
    return row


def _is_prose(rows: list[list[str]]) -> bool:
    """Columns of running text (a two-column page) are not a table: most cells are long sentences."""
    cells = [c for r in rows for c in r if c]
    return sum(len(c) >= _PROSE_CHARS for c in cells) >= 0.6 * len(cells)


class PdfTableExtractor:
    """Extracts tables from a PDF page by lining words up in columns."""

    name = "table"

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
        blocks: list[Block] = []
        lines = view.free_lines()
        i = 0
        while i < len(lines):
            cells = lines[i].cells()
            if len(cells) < 2:
                i += 1
                continue
            anchors = [left for _, left in cells]
            rows = [[text for text, _ in cells]]
            used = [lines[i]]
            j = i + 1
            while j < len(lines) and lines[j].top - used[-1].top <= _MAX_GAP_EM * used[-1].size:
                placed = _place(lines[j], anchors)
                if placed is None or sum(bool(c) for c in placed) < 2:
                    break
                rows.append(placed)
                used.append(lines[j])
                j += 1
            if len(rows) >= 2 and not _is_prose(rows):
                for line in used:
                    line.claimed = True
                grid = tuple(tuple(r) for r in rows)
                blocks.append(
                    Block(
                        BlockKind.TABLE,
                        "\n".join(" | ".join(r) for r in grid),
                        page=view.number,
                        box=view.line_box(used),
                        rows=grid,
                        parser="pdf-table",
                    )
                )
            i = j if len(rows) >= 2 and used[0].claimed else i + 1
        return blocks
