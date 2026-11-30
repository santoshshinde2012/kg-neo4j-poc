"""Ports for the PDF reader: text, table, picture and form extractors."""

from __future__ import annotations

from typing import Protocol

from kg_poc.docint.model import Block
from kg_poc.docint.pdf.view import PageView


class ElementExtractor(Protocol):
    """Finds one kind of element on a page. It claims what it takes so the next extractor does not read it again."""

    name: str

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
