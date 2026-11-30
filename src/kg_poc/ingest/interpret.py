"""Interpret consolidated rows into instruction drafts, keeping mentions, proposed matches and source location."""

from __future__ import annotations

import re
from collections.abc import Sequence

from kg_poc.domain.extraction import InstructionDraft, SettingsTable
from kg_poc.domain.model import EntityKind, Manual
from kg_poc.ingest.passages import row_markers, row_passage_id
from kg_poc.ports import EntityResolver

_NUMBER = re.compile(r"^\d+(\.\d+)?$")


class RowInterpreter:
    """Turns each settings-table row into an instruction draft."""

    def __init__(self, resolver: EntityResolver) -> None:
        """Create the row interpreter."""
        self._resolver = resolver

    def interpret(self, doc: Manual, tables: Sequence[SettingsTable]) -> list[InstructionDraft]:
        """Turn table rows into instruction drafts."""
        drafts: list[InstructionDraft] = []
        for t_index, table in enumerate(tables, start=1):
            for row in table.rows:
                cells = row.cells
                temperature_text = cells.get("temperature", "").strip()
                markers = row_markers(cells.get("notes", ""))
                drafts.append(
                    InstructionDraft(
                        doc_version_id=doc.version_id,
                        sha256=doc.sha256,
                        appliance_id=doc.appliance_id,
                        region=doc.region,
                        page=row.page,
                        section=table.section,
                        row=row.row,
                        passage_id=row_passage_id(doc.version_id, row.page, t_index, row.row),
                        food_mention=cells.get("food", "").strip(),
                        mode_mention=cells.get("mode", "").strip(),
                        food_candidates=self._resolver.candidates(EntityKind.FOOD, cells.get("food", "")),
                        mode_candidates=self._resolver.candidates(EntityKind.MODE, cells.get("mode", "")),
                        temperature_text=temperature_text,
                        temperature_value=float(temperature_text) if _NUMBER.match(temperature_text) else None,
                        unit=cells.get("unit", "").strip(),
                        cook_time=cells.get("cook time", "").strip(),
                        accessory=cells.get("accessory", "").strip(),
                        markers=markers,
                        footnotes={m: table.footnotes.get(m) for m in markers},
                    )
                )
        return drafts
