"""Typed blocks and the lexical graph: Document, Section, Chunk, and Table, Figure and Form artifacts.

The words are the article's own. A block is what a reader finds in a file; a chunk is what search returns. Each block
and chunk carries its provenance: file, page, box (where on the page), parser and a "where am I" line.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum

Box = tuple[float, float, float, float]  # left, top, right, bottom, as fractions of the page (0 to 1)


class BlockKind(StrEnum):
    """The block kind values."""

    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST = "list"
    TABLE = "table"
    FIGURE = "figure"
    FORM_FIELD = "form_field"
    COMMENT = "comment"
    NOTE = "note"  # speaker notes
    TRACKED_CHANGE = "tracked_change"
    EQUATION = "equation"
    CODE = "code"
    HEADER = "header"
    FOOTER = "footer"


HIDDEN_KINDS = frozenset({BlockKind.COMMENT, BlockKind.NOTE, BlockKind.TRACKED_CHANGE})
NOISE_KINDS = frozenset({BlockKind.HEADER, BlockKind.FOOTER})
ARTIFACT_KINDS = frozenset({BlockKind.TABLE, BlockKind.FIGURE, BlockKind.FORM_FIELD})


@dataclass(frozen=True, slots=True)
class Block:
    """One typed piece of a file, in reading order, with where it came from."""

    kind: BlockKind
    text: str
    page: int = 1
    box: Box | None = None
    level: int = 0  # heading level (1 is the top)
    rows: tuple[tuple[str, ...], ...] = ()  # table rows (first row is the header) or form fields as (name, value)
    points: tuple[tuple[str, float], ...] = ()  # chart data points as (label, value)
    caption: str = ""
    quality: float | None = None  # OCR confidence from 0 to 1 for text read from a picture
    parser: str = ""
    hidden: bool = False  # a hidden sheet, row or layer; kept and labeled so answers can leave it out


@dataclass(frozen=True, slots=True)
class DocumentRecord:
    """One file version. A new version is a new record with its own valid dates; the old one stays."""

    id: str  # "<key>@<version>"
    key: str
    title: str
    path: str
    doc_type: str
    version: str
    sha256: str
    parser: str
    valid_from: str | None = None  # ISO date
    valid_to: str | None = None
    parent_id: str | None = None  # the archive this file came from
    metadata: tuple[tuple[str, str], ...] = ()  # headers, footers and page numbers kept out of the text

    @property
    def acl(self) -> tuple[str, ...]:
        """The source's access rules as captured at intake. They are shown, never enforced here."""
        return tuple(v for k, v in self.metadata if k == "acl")

    @property
    def pii_masked(self) -> dict[str, int]:
        """Return the count of masked personal data by kind."""
        return {k.split(":", 1)[1]: int(v) for k, v in self.metadata if k.startswith("pii_masked:")}

    def is_valid_on(self, day: str) -> bool:
        """Return whether the document is valid on the given day."""
        return (self.valid_from is None or self.valid_from <= day) and (self.valid_to is None or day <= self.valid_to)


@dataclass(frozen=True, slots=True)
class Section:
    """A heading and the chunks under it."""

    id: str
    doc_id: str
    title: str
    level: int
    page_start: int
    order: int


@dataclass(frozen=True, slots=True)
class Chunk:
    """A piece of text small enough to search and big enough to make sense, with a "where am I" line in front."""

    id: str
    doc_id: str
    section_id: str
    text: str
    context_line: str
    page: int
    box: Box | None
    order: int
    kind: str = "text"  # text, table_summary, figure_summary, form_summary, comment, note, tracked_change
    hidden: bool = False
    quality: float | None = None
    embedding_model: str = ""

    @property
    def indexed_text(self) -> str:
        """What the search indexes see: the context line, then the text."""
        return f"{self.context_line}\n{self.text}"


@dataclass(frozen=True, slots=True)
class Artifact:
    """A table, figure or form kept whole. Its short text summary is a searchable chunk that points back to it."""

    id: str
    kind: str  # Table, Figure or Form
    doc_id: str
    section_id: str
    page: int
    box: Box | None
    summary: str
    data: dict[str, object] = field(default_factory=dict)
    chunk_id: str = ""
    quality: float | None = None

    @property
    def data_json(self) -> str:
        """Return the artifact's data as JSON text."""
        return json.dumps(self.data, sort_keys=True)


@dataclass(frozen=True, slots=True)
class ReadResult:
    """What a reader found: the blocks, and a warning for anything it could not read faithfully."""

    blocks: tuple[Block, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReviewItem:
    """Part of a file that was read with a problem (a scan nobody could read, a table that did not parse)."""

    doc_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class Rejected:
    """A file that did not become part of the corpus. It goes to the review queue with the reason."""

    path: str
    reason: str
    stage: str  # front-door or reader


@dataclass(frozen=True, slots=True)
class CorpusBuild:
    """Everything one ingest produced: documents, sections, chunks, artifacts and holds."""

    documents: tuple[DocumentRecord, ...] = ()
    sections: tuple[Section, ...] = ()
    chunks: tuple[Chunk, ...] = ()
    artifacts: tuple[Artifact, ...] = ()
    rejected: tuple[Rejected, ...] = ()
    review: tuple[ReviewItem, ...] = ()
    notes: tuple[str, ...] = ()

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""
        return {
            "Document": len(self.documents),
            "Section": len(self.sections),
            "Chunk": len(self.chunks),
            "Table": sum(a.kind == "Table" for a in self.artifacts),
            "Figure": sum(a.kind == "Figure" for a in self.artifacts),
            "Form": sum(a.kind == "Form" for a in self.artifacts),
        }
