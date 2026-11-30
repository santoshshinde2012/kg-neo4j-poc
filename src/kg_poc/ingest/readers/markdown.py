"""Markdown and plain-text reader. Pages are marked with ``<!-- page N -->`` comments."""

from __future__ import annotations

import re
from pathlib import Path

from kg_poc.domain.model import Page

_PAGE_MARK = re.compile(r"^<!--\s*page\s+(\d+)\s*-->\s*$", re.IGNORECASE)


class MarkdownReader:
    """Reader for Markdown files."""

    name = "markdown-text"
    suffixes = frozenset({".md", ".markdown", ".txt"})

    def read(self, path: Path) -> list[Page]:
        """Read the Markdown file into pages."""
        pages: list[Page] = []
        number = 1
        buf: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            mark = _PAGE_MARK.match(line.strip())
            if mark:
                if any(b.strip() for b in buf):
                    pages.append(Page(number=number, text="\n".join(buf).strip(), reader=self.name))
                number = int(mark.group(1))
                buf = []
            else:
                buf.append(line)
        if any(b.strip() for b in buf):
            pages.append(Page(number=number, text="\n".join(buf).strip(), reader=self.name))
        return pages
