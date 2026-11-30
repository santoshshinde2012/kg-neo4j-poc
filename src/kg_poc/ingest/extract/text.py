"""Small text helpers shared by the extractor and the passage builder."""

from __future__ import annotations

import re

_HEADING = re.compile(r"^(#{1,6}\s+\S.*|\d+(\.\d+)*\.?\s+[A-Z][^|:]{0,70})$")
_SEPARATOR_CELL = re.compile(r"^:?-{2,}:?$")
FOOTNOTE = re.compile(r"^(F\d+)\s*[:.]\s+(\S.*)$")


def is_heading(line: str) -> bool:
    """Return whether the line is a heading."""
    return bool(_HEADING.match(line.strip()))


def heading_text(line: str) -> str:
    """Return the heading text without its markers."""
    return line.strip().lstrip("#").strip()


def split_row(line: str) -> tuple[str, ...] | None:
    """Cells of a pipe table row, or None when the line is not a table row."""
    stripped = line.strip()
    if stripped.count("|") < 3:
        return None
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return tuple(" ".join(cell.split()) for cell in stripped.split("|"))


def is_separator(cells: tuple[str, ...]) -> bool:
    """Return whether the cells form a table separator row."""
    return all(_SEPARATOR_CELL.match(c.replace(" ", "")) for c in cells if c) and any(cells)


def normalize(text: str) -> str:
    """Normalize whitespace in text."""
    return " ".join(text.lower().split())
