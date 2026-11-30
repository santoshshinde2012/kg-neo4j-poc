"""Born-digital PDF reader using the embedded text layer (pypdf).

A multimodal model that looks at each rendered page is not used here. This reader is the offline, deterministic
substitute for simple born-digital pages only: a page with no text layer (a scan) is returned empty and the pipeline
reports it, instead of pretending it was read.
"""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader as _PyPdfReader

from kg_poc.domain.model import Page


class PdfTextReader:
    """Reader for PDF text files."""

    name = "pdf-text-layer"
    suffixes = frozenset({".pdf"})

    def read(self, path: Path) -> list[Page]:
        """Read the PDF text layer into pages."""
        reader = _PyPdfReader(str(path))
        pages: list[Page] = []
        for index, page in enumerate(reader.pages, start=1):
            text = page.extract_text(extraction_mode="layout") or ""
            lines = [line.rstrip() for line in text.splitlines()]
            pages.append(
                Page(number=index, text="\n".join(line.strip() for line in lines if line.strip()), reader=self.name)
            )
        return pages
