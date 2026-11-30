"""Consolidation (the hybrid design article, step 4; the PDF-to-graph article, cross-page tables).

Fragments merge only when they are compatible: same document version, identical column meanings, consecutive pages,
and the continuation starts its page. A matching header alone never authorizes a merge across documents or gaps.
Footnotes are pooled across the merged table, so a footnote printed on the last page still qualifies earlier rows.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from kg_poc.domain.extraction import SettingsTable, TableFragment, TableRow


@dataclass
class _Building:
    """A settings table being assembled from fragments."""

    doc_version_id: str
    section: str
    header: tuple[str, ...]
    pages: list[int] = field(default_factory=list)
    rows: list[TableRow] = field(default_factory=list)
    footnotes: dict[str, str] = field(default_factory=dict)
    conflicts: set[str] = field(default_factory=set)

    def add(self, fragment: TableFragment) -> None:
        """Add a table fragment."""
        self.pages.append(fragment.page)
        for cells in fragment.rows:
            padded = tuple(cells) + ("",) * (len(self.header) - len(cells))
            self.rows.append(
                TableRow(page=fragment.page, row=len(self.rows) + 1, cells=dict(zip(self.header, padded, strict=False)))
            )
        for marker, text in fragment.footnotes.items():
            if marker in self.footnotes and self.footnotes[marker] != text:
                self.conflicts.add(marker)
            self.footnotes.setdefault(marker, text)

    def freeze(self) -> SettingsTable:
        """Finish the table."""
        notes = {k: v for k, v in self.footnotes.items() if k not in self.conflicts}
        return SettingsTable(
            doc_version_id=self.doc_version_id,
            section=self.section,
            header=self.header,
            rows=tuple(self.rows),
            footnotes=notes,
            pages=tuple(self.pages),
        )


class FragmentConsolidator:
    """Joins table fragments that continue across pages into complete tables."""

    def consolidate(self, fragments: Sequence[TableFragment]) -> tuple[list[SettingsTable], list[str]]:
        """Merge table fragments into complete settings tables."""
        warnings: list[str] = []
        tables: list[_Building] = []
        ordered = sorted(fragments, key=lambda f: (f.doc_version_id, f.page))
        for fragment in ordered:
            current = tables[-1] if tables else None
            if current is not None and self._continues(current, fragment):
                current.add(fragment)
                continue
            if current is not None and fragment.starts_page and current.doc_version_id == fragment.doc_version_id:
                warnings.append(
                    f"{fragment.doc_version_id} p.{fragment.page}: table starts the page but is not a compatible "
                    f"continuation of the table on p.{current.pages[-1]}; kept separate"
                )
            building = _Building(fragment.doc_version_id, fragment.section, fragment.header)
            building.add(fragment)
            tables.append(building)
        for table in tables:
            for marker in sorted(table.conflicts):
                warnings.append(f"{table.doc_version_id}: footnote {marker} has two different texts; left unresolved")
        return [t.freeze() for t in tables], warnings

    @staticmethod
    def _continues(current: _Building, fragment: TableFragment) -> bool:
        """Return whether the fragment continues the table being built."""
        return (
            fragment.starts_page
            and fragment.doc_version_id == current.doc_version_id
            and fragment.header == current.header
            and fragment.page == current.pages[-1] + 1
        )
