"""Chunking in levels, not by blind length: Document, Section (follows the headings), Chunk, Table, Figure.

Rules: never cut a table or a list in the middle; a table is kept whole and gets a short text
summary that search can find; each chunk gets a "where am I" line (document title, section path, page); neighbors
(previous and next) are linked by reading order; a little overlap carries the last sentence into the next text chunk;
headers, footers and page numbers leave the text and stay as metadata; comments, notes and tracked changes are kept,
labeled hidden, so they can be filtered out of answers.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from kg_poc.docint.model import (
    ARTIFACT_KINDS,
    HIDDEN_KINDS,
    NOISE_KINDS,
    Artifact,
    Block,
    BlockKind,
    Box,
    Chunk,
    DocumentRecord,
    Section,
)

MAX_CHARS = 700
OVERLAP_CHARS = 160
SUMMARY_ROWS = 12
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_JOINABLE = frozenset({BlockKind.PARAGRAPH, BlockKind.LIST, BlockKind.CODE, BlockKind.EQUATION})


@dataclass(frozen=True, slots=True)
class DocumentParts:
    """The sections, chunks and artifacts a document was split into."""

    sections: tuple[Section, ...]
    chunks: tuple[Chunk, ...]
    artifacts: tuple[Artifact, ...]
    metadata: tuple[tuple[str, str], ...]


@dataclass
class _Cursor:
    """Position and buffers while a document is split into chunks."""

    doc: DocumentRecord
    max_chars: int
    sections: list[Section] = field(default_factory=list)
    chunks: list[Chunk] = field(default_factory=list)
    artifacts: list[Artifact] = field(default_factory=list)
    metadata: list[tuple[str, str]] = field(default_factory=list)
    path: list[tuple[int, str]] = field(default_factory=list)
    pending: list[Block] = field(default_factory=list)
    carry: str = ""

    def section(self) -> Section:
        """Return the section being filled, opening a default one if needed."""
        if not self.sections:
            self.open_section(1, self.doc.title, 1)
        return self.sections[-1]

    def open_section(self, level: int, title: str, page: int) -> None:
        """Close the current chunk and start a new section."""
        self.sections.append(
            Section(f"{self.doc.id}:s{len(self.sections) + 1}", self.doc.id, title, level, page, len(self.sections) + 1)
        )

    def context_line(self, page: int) -> str:
        """Return the where-am-I line for the next chunk."""
        trail = " > ".join(t for _lvl, t in self.path if t != self.doc.title)
        where = f"{self.doc.title} > {trail}" if trail else self.doc.title
        return f"{where} (page {page})"

    def add_chunk(
        self,
        text: str,
        page: int,
        *,
        kind: str = "text",
        box: Box | None = None,
        quality: float | None = None,
        hidden: bool = False,
    ) -> str:
        """Add one chunk to the current section and return its id."""
        hidden = hidden or kind in {k.value for k in HIDDEN_KINDS}
        chunk = Chunk(
            id=f"{self.doc.id}:c{len(self.chunks) + 1:03d}",
            doc_id=self.doc.id,
            section_id=self.section().id,
            text=text,
            context_line=self.context_line(page),
            page=page,
            box=box,
            order=len(self.chunks) + 1,
            kind=kind,
            hidden=hidden,
            quality=quality,
        )
        self.chunks.append(chunk)
        return chunk.id

    def flush(self) -> None:
        """Turn the buffered text into a chunk."""
        if not self.pending:
            return
        text = "\n\n".join(b.text for b in self.pending)
        if self.carry:
            text = f"{self.carry} {text}"
        first = self.pending[0]
        last_para = next((b for b in reversed(self.pending) if b.kind is BlockKind.PARAGRAPH), None)
        self.carry = _last_sentence(last_para.text) if last_para and not last_para.hidden else ""
        hidden = all(b.hidden for b in self.pending)
        self.add_chunk(text, first.page, box=first.box, quality=_ocr_quality(self.pending), hidden=hidden)
        self.pending = []


def _ocr_quality(blocks: Sequence[Block]) -> float | None:
    """The OCR confidence of a chunk: weighted by words over its blocks, or None when no block was read by OCR.

    A block that was not read by OCR counts as certain (1.0), so mixing in typed text never lowers the score.
    """
    if all(b.quality is None for b in blocks):
        return None
    weights = [(1.0 if b.quality is None else b.quality, max(len(b.text.split()), 1)) for b in blocks]
    return round(sum(q * w for q, w in weights) / sum(w for _, w in weights), 3)


def _last_sentence(text: str) -> str:
    """Return the last sentence of the text, used as overlap."""
    last = _SENTENCE.split(text.strip())[-1]
    return last if 0 < len(last) <= OVERLAP_CHARS else ""


def _split_paragraph(block: Block, limit: int) -> list[Block]:
    """Split an over-long paragraph on sentence ends. Lists, code, equations and tables are never split."""
    if block.kind is not BlockKind.PARAGRAPH or len(block.text) <= limit:
        return [block]
    parts: list[Block] = []
    current = ""
    for sentence in _SENTENCE.split(block.text):
        if current and len(current) + len(sentence) + 1 > limit:
            parts.append(
                Block(
                    block.kind,
                    current,
                    block.page,
                    block.box,
                    quality=block.quality,
                    parser=block.parser,
                    hidden=block.hidden,
                )
            )
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    parts.append(
        Block(
            block.kind, current, block.page, block.box, quality=block.quality, parser=block.parser, hidden=block.hidden
        )
    )
    return parts


def table_summary(block: Block) -> str:
    """Return a short text summary of a table block."""
    header, *body = block.rows
    lines = [f"Table with {len(body)} rows. Columns: {', '.join(header)}."]
    lines.extend(" | ".join(r) for r in body[:SUMMARY_ROWS])
    if len(body) > SUMMARY_ROWS:
        lines.append(f"... {len(body) - SUMMARY_ROWS} more rows in the table.")
    return "\n".join(lines)


def figure_summary(block: Block) -> str:
    """Return a short text summary of a figure block."""
    parts = [block.caption or block.text or "Figure"]
    if block.points:
        parts.append("Data points: " + ", ".join(f"{label} {value:g}" for label, value in block.points))
    return " ".join(p for p in parts if p)


def form_summary(block: Block) -> str:
    """Return a short text summary of a form block."""
    return "Form fields: " + "; ".join(f"{name}: {value}" for name, value in block.rows)


def _artifact(cur: _Cursor, block: Block) -> None:
    """Record a table, figure or form block as an artifact."""
    cur.flush()
    cur.carry = ""
    section = cur.section()
    data: dict[str, object]
    if block.kind is BlockKind.TABLE:
        kind, summary, data = "Table", table_summary(block), {"rows": [list(r) for r in block.rows]}
        chunk_kind = "table_summary"
    elif block.kind is BlockKind.FIGURE:
        kind, summary = "Figure", figure_summary(block)
        data = {"caption": block.caption, "points": [[label, v] for label, v in block.points]}
        chunk_kind = "figure_summary"
    else:
        kind, summary = "Form", form_summary(block)
        data = {"fields": [list(r) for r in block.rows]}
        chunk_kind = "form_summary"
    chunk_id = cur.add_chunk(
        summary, block.page, kind=chunk_kind, box=block.box, quality=block.quality, hidden=block.hidden
    )
    cur.artifacts.append(
        Artifact(
            id=f"{cur.doc.id}:a{len(cur.artifacts) + 1}",
            kind=kind,
            doc_id=cur.doc.id,
            section_id=section.id,
            page=block.page,
            box=block.box,
            summary=summary,
            data=data,
            chunk_id=chunk_id,
            quality=block.quality,
        )
    )


def build_parts(doc: DocumentRecord, blocks: Sequence[Block], max_chars: int = MAX_CHARS) -> DocumentParts:
    """Split a document's blocks into sections, chunks and artifacts."""
    cur = _Cursor(doc, max_chars)
    for block in blocks:
        if block.kind in NOISE_KINDS:
            cur.metadata.append((block.kind.value, block.text))
        elif block.kind is BlockKind.HEADING:
            cur.flush()
            cur.carry = ""
            cur.path = [(lvl, t) for lvl, t in cur.path if lvl < block.level] + [(block.level, block.text)]
            cur.open_section(block.level, block.text, block.page)
        elif block.kind in ARTIFACT_KINDS:
            _artifact(cur, block)
        elif block.kind in HIDDEN_KINDS:
            cur.flush()
            cur.add_chunk(block.text, block.page, kind=block.kind.value, box=block.box, hidden=True)
        else:
            for piece in _split_paragraph(block, max_chars):
                size = sum(len(b.text) for b in cur.pending) + len(piece.text)
                if cur.pending and (
                    size > max_chars or piece.page != cur.pending[0].page or piece.hidden != cur.pending[0].hidden
                ):
                    cur.flush()  # hidden text never shares a chunk with visible text, so it cannot leak through it
                cur.pending.append(piece)
    cur.flush()
    return DocumentParts(tuple(cur.sections), tuple(cur.chunks), tuple(cur.artifacts), tuple(cur.metadata))
