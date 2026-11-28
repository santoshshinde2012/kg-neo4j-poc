"""Intermediate extraction records: what a parser read from a page, before consolidation and validation."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class TableRow:
    page: int
    row: int  # 1-based position within the consolidated table
    cells: dict[str, str]


@dataclass(frozen=True, slots=True)
class TableFragment:
    """Part of one use-rate table found on one page."""

    doc_version_id: str
    page: int
    section: str
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    footnotes: dict[str, str] = field(default_factory=dict)
    starts_page: bool = False  # the header is the first content on the page (a continuation candidate)


@dataclass(frozen=True, slots=True)
class UseRateTable:
    """A consolidated table: compatible fragments merged, footnotes pooled across its pages."""

    doc_version_id: str
    section: str
    header: tuple[str, ...]
    rows: tuple[TableRow, ...]
    footnotes: dict[str, str]
    pages: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class InstructionDraft:
    """One interpreted table row before validation. Unresolved values stay None or empty; nothing is guessed."""

    doc_version_id: str
    sha256: str
    product_id: str
    market: str
    page: int
    section: str
    row: int
    passage_id: str
    crop_mention: str
    pest_mention: str
    crop_candidates: tuple[str, ...]
    pest_candidates: tuple[str, ...]
    rate_text: str
    rate_value: float | None
    unit: str
    timing: str
    method: str
    markers: tuple[str, ...]
    footnotes: dict[str, str | None]
