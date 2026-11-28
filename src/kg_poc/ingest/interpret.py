"""Interpret consolidated rows into instruction drafts, keeping mentions, proposed matches and source location."""

from __future__ import annotations

import re
from collections.abc import Sequence

from kg_poc.domain.extraction import InstructionDraft, UseRateTable
from kg_poc.domain.model import EntityKind, LabelDocument
from kg_poc.ingest.passages import row_markers, row_passage_id
from kg_poc.ports import EntityResolver

_NUMBER = re.compile(r"^\d+(\.\d+)?$")


class RowInterpreter:
    def __init__(self, resolver: EntityResolver) -> None:
        self._resolver = resolver

    def interpret(self, doc: LabelDocument, tables: Sequence[UseRateTable]) -> list[InstructionDraft]:
        drafts: list[InstructionDraft] = []
        for t_index, table in enumerate(tables, start=1):
            for row in table.rows:
                cells = row.cells
                rate_text = cells.get("rate", "").strip()
                markers = row_markers(cells.get("notes", ""))
                drafts.append(
                    InstructionDraft(
                        doc_version_id=doc.version_id,
                        sha256=doc.sha256,
                        product_id=doc.product_id,
                        market=doc.market,
                        page=row.page,
                        section=table.section,
                        row=row.row,
                        passage_id=row_passage_id(doc.version_id, row.page, t_index, row.row),
                        crop_mention=cells.get("crop", "").strip(),
                        pest_mention=cells.get("pest", "").strip(),
                        crop_candidates=self._resolver.candidates(EntityKind.CROP, cells.get("crop", "")),
                        pest_candidates=self._resolver.candidates(EntityKind.PEST, cells.get("pest", "")),
                        rate_text=rate_text,
                        rate_value=float(rate_text) if _NUMBER.match(rate_text) else None,
                        unit=cells.get("unit", "").strip(),
                        timing=cells.get("timing", "").strip(),
                        method=cells.get("method", "").strip(),
                        markers=markers,
                        footnotes={m: table.footnotes.get(m) for m in markers},
                    )
                )
        return drafts
