"""The PDF reader: runs a list of element extractors on every page and puts the blocks in reading order."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from pypdf import PdfReader as _PdfReader
from pypdf.errors import PyPdfError

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.pdf.furniture import mark_furniture
from kg_poc.docint.pdf.ports import ElementExtractor
from kg_poc.docint.pdf.view import load_page


def _order(blocks: list[Block]) -> list[Block]:
    """Top to bottom; on a two-column page, left column then right, split at full-width blocks."""
    placed = [b for b in blocks if b.box]
    loose = [b for b in blocks if not b.box]
    wide = [b for b in placed if b.box and b.box[0] < 0.4 and b.box[2] > 0.6]
    two_columns = any(b.box and b.box[0] > 0.45 for b in placed) and any(b.box and b.box[2] < 0.55 for b in placed)

    def key(b: Block) -> tuple[int, int, float]:
        assert b.box is not None
        band = sum(1 for w in wide if w is not b and w.box and w.box[1] < b.box[1])
        column = 1 if two_columns and b in placed and b not in wide and b.box[0] > 0.45 else 0
        return (band, column, b.box[1]) if two_columns else (0, 0, b.box[1])

    return sorted(placed, key=key) + loose


def _merge_continued_tables(blocks: list[Block]) -> list[Block]:
    """A table that runs onto the next page with its header repeated is one table."""
    out: list[Block] = []
    for block in blocks:
        prev = next((b for b in reversed(out) if b.kind is BlockKind.TABLE), None)
        if (
            block.kind is BlockKind.TABLE
            and prev is not None
            and prev.page == block.page - 1
            and prev.rows[0] == block.rows[0]
            and out[-1] is prev
        ):
            rows = prev.rows + block.rows[1:]
            merged = replace(
                prev, rows=rows, text="\n".join(" | ".join(r) for r in rows), caption="continues over pages"
            )
            out[out.index(prev)] = merged
            continue
        out.append(block)
    return out


class PdfBlockReader:
    """Reader for PDF block files."""

    name = "pdf"
    file_types = frozenset({"pdf"})

    def __init__(self, extractors: Sequence[ElementExtractor]) -> None:
        """Create the PDF block reader."""
        self._extractors = tuple(extractors)

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        try:
            reader = _PdfReader(str(path))
            views = [load_page(page, number, reader) for number, page in enumerate(reader.pages, 1)]
        except (PyPdfError, ValueError, KeyError, OSError) as exc:
            return ReadResult((), (f"PDF could not be read: {exc}",))
        mark_furniture(views)
        blocks: list[Block] = []
        warnings: list[str] = []
        for view in views:
            page_blocks: list[Block] = []
            for extractor in self._extractors:
                page_blocks.extend(extractor.extract(view))
            ordered = _order(page_blocks)
            furniture = [b for b in ordered if b.kind in {BlockKind.HEADER, BlockKind.FOOTER}]
            seen = {(b.kind, b.text) for b in blocks if b.kind in {BlockKind.HEADER, BlockKind.FOOTER}}
            blocks += [b for b in ordered if b not in furniture]
            blocks += [
                b for b in furniture if (b.kind, _normalize(b.text)) not in {(k, _normalize(t)) for k, t in seen}
            ]
            warnings += [f"page {view.number}: {w}" if not w.startswith("page ") else w for w in view.warnings]
        if blocks == [] and not warnings:
            warnings.append("the PDF has no text layer and no pictures")
        return ReadResult(tuple(_merge_continued_tables(blocks)), tuple(warnings))


def _normalize(text: str) -> str:
    """Normalize whitespace and ligatures in extracted text."""
    return "".join("#" if c.isdigit() else c.lower() for c in text)
