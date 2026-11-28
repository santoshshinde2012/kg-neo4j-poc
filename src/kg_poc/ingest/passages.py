"""Passage building: section passages plus one contextual passage per cooking-guide row.

A row passage keeps the column headers, the row's cells verbatim and the full text of every footnote the row cites,
so retrieval returns a temperature together with its conditions (the PDF-to-graph article, "keep the footnote with
the row").
"""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.domain.extraction import SettingsTable
from kg_poc.domain.model import EvidenceRef, Manual, Page, Passage
from kg_poc.ingest.extract.text import heading_text, is_heading


def row_passage_id(doc_version_id: str, page: int, table_index: int, row: int) -> str:
    return f"{doc_version_id}:p{page}:t{table_index}:r{row}"


def row_markers(notes: str) -> tuple[str, ...]:
    return tuple(m for m in (part.strip() for part in notes.replace(";", ",").split(",")) if m)


class SectionAndRowPassageBuilder:
    def build(self, doc: Manual, pages: Sequence[Page], tables: Sequence[SettingsTable]) -> list[Passage]:
        passages = [p for page in pages for p in self._sections(doc, page)]
        for t_index, table in enumerate(tables, start=1):
            for row in table.rows:
                markers = row_markers(row.cells.get("notes", ""))
                cells = "; ".join(f"{h.capitalize()}: {row.cells.get(h, '')}" for h in table.header)
                notes = " ".join(f"{m}: {table.footnotes[m]}" for m in markers if m in table.footnotes)
                text = f"Cooking guide table ({table.section}), manual {doc.version_id}. {cells}." + (
                    f" Footnotes: {notes}" if notes else ""
                )
                passages.append(
                    Passage(
                        passage_id=row_passage_id(doc.version_id, row.page, t_index, row.row),
                        text=text,
                        evidence=EvidenceRef(doc.version_id, doc.sha256, row.page, table.section, row.row),
                        kind="table_row",
                    )
                )
        return passages

    @staticmethod
    def _sections(doc: Manual, page: Page) -> list[Passage]:
        sections: list[tuple[str, list[str]]] = [(f"page {page.number}", [])]
        for line in page.text.splitlines():
            if is_heading(line):
                sections.append((heading_text(line), []))
            elif line.strip():
                sections[-1][1].append(line.strip())
        out: list[Passage] = []
        for index, (title, body) in enumerate(s for s in sections if s[1]):
            out.append(
                Passage(
                    passage_id=f"{doc.version_id}:p{page.number}:s{index + 1}",
                    text=f"{title}. " + " ".join(body),
                    evidence=EvidenceRef(doc.version_id, doc.sha256, page.number, title),
                    kind="section",
                )
            )
        return out
