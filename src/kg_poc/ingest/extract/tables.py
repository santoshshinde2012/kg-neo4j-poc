"""Deterministic cooking-guide table extractor.

This is the offline default for the schema-specific parsing task in the hybrid design article, step 3. A model-backed
extractor can implement the same ``TableExtractor`` port; consolidation, validation and evidence checks stay unchanged.
Only tables whose header matches the ontology's cooking-guide header are parsed. Other tables remain document evidence.
"""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.domain.extraction import TableFragment
from kg_poc.domain.model import Manual, Page
from kg_poc.domain.ontology import SETTINGS_HEADER
from kg_poc.ingest.extract.text import FOOTNOTE, heading_text, is_heading, is_separator, normalize, split_row


class MarkdownTableExtractor:
    """Extractor for Markdown pipe tables."""

    def __init__(self, header: tuple[str, ...] = SETTINGS_HEADER) -> None:
        """Create the Markdown table extractor."""
        self._header = header

    def extract(self, doc: Manual, pages: Sequence[Page]) -> list[TableFragment]:
        """Extract table fragments from the pages."""
        fragments: list[TableFragment] = []
        for page in pages:
            fragments.extend(self._page_fragments(doc, page))
        return fragments

    def _page_fragments(self, doc: Manual, page: Page) -> list[TableFragment]:
        """Extract the table fragments of one page."""
        lines = page.text.splitlines()
        footnotes = {m.group(1): m.group(2).strip() for m in (FOOTNOTE.match(x.strip()) for x in lines) if m}
        fragments: list[TableFragment] = []
        section = f"page {page.number}"
        seen_body_text = False
        index = 0
        while index < len(lines):
            line = lines[index]
            cells = split_row(line)
            if cells is not None and tuple(normalize(c) for c in cells) == self._header:
                rows: list[tuple[str, ...]] = []
                starts_page = not seen_body_text
                index += 1
                while index < len(lines):
                    row = split_row(lines[index])
                    if row is None:
                        break
                    if not is_separator(row):
                        rows.append(row)
                    index += 1
                fragments.append(
                    TableFragment(
                        doc_version_id=doc.version_id,
                        page=page.number,
                        section=section,
                        header=self._header,
                        rows=tuple(rows),
                        footnotes=dict(footnotes),
                        starts_page=starts_page,
                    )
                )
                seen_body_text = True
                continue
            if line.strip():
                if is_heading(line):
                    section = heading_text(line)
                else:
                    seen_body_text = True
            index += 1
        return fragments
