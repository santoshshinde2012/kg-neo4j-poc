"""Intermediate extraction records: what a parser read from a page, before consolidation and validation."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class TableRow:
    """One row of a settings table."""

    page: int
    row: int  # 1-based position within the consolidated table
    cells: dict[str, str]


@dataclass(frozen=True, slots=True)
class TableFragment:
    """Part of one cooking-guide table found on one page."""

    doc_version_id: str
    page: int
    section: str
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    footnotes: dict[str, str] = field(default_factory=dict)
    starts_page: bool = False  # the header is the first content on the page (a continuation candidate)


@dataclass(frozen=True, slots=True)
class SettingsTable:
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
    appliance_id: str
    region: str
    page: int
    section: str
    row: int
    passage_id: str
    food_mention: str
    mode_mention: str
    food_candidates: tuple[str, ...]
    mode_candidates: tuple[str, ...]
    temperature_text: str
    temperature_value: float | None
    unit: str
    cook_time: str
    accessory: str
    markers: tuple[str, ...]
    footnotes: dict[str, str | None]
