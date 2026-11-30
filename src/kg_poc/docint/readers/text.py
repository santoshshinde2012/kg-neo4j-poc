"""Plain text has no structure, so headings, lists and paragraphs are guessed from the shape of the lines."""

from __future__ import annotations

import re
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.decoding import read_text

_NUMBERED_HEADING = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+[A-Z][^.!?]{0,70}$")
_LIST = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+\S")
_UNDERLINE = re.compile(r"^(=+|-+)\s*$")


def _heading_level(line: str, following: str | None) -> int:
    """Return the heading level of a line, or zero."""
    stripped = line.strip()
    if following is not None and _UNDERLINE.match(following) and len(following.strip()) >= 3 and stripped:
        return 1 if following.strip().startswith("=") else 2
    if m := _NUMBERED_HEADING.match(stripped):
        return min(m.group(1).count(".") + 1, 6)
    if 2 < len(stripped) <= 60 and stripped.isupper() and not stripped.endswith("."):
        return 1
    return 0


class TextBlockReader:
    """Reader for plain text files."""

    name = "plain-text"
    file_types = frozenset({"text"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        return ReadResult(tuple(parse_text(read_text(path), self.name)))


def parse_text(text: str, parser: str = "plain-text") -> list[Block]:
    """Parse plain text into blocks."""
    lines = text.splitlines()
    blocks: list[Block] = []
    paragraph: list[str] = []
    items: list[str] = []

    def close() -> None:
        if paragraph:
            blocks.append(Block(BlockKind.PARAGRAPH, " ".join(paragraph), parser=parser))
            paragraph.clear()
        if items:
            blocks.append(Block(BlockKind.LIST, "\n".join(items), parser=parser))
            items.clear()

    skip = False
    for i, line in enumerate(lines):
        if skip:
            skip = False
            continue
        following = lines[i + 1] if i + 1 < len(lines) else None
        if not line.strip():
            close()
        elif level := _heading_level(line, following):
            close()
            blocks.append(Block(BlockKind.HEADING, line.strip(), level=level, parser=parser))
            skip = following is not None and bool(_UNDERLINE.match(following))
        elif _LIST.match(line):
            if paragraph:
                close()
            items.append(line.rstrip())
        else:
            if items:
                close()
            paragraph.append(line.strip())
    close()
    return blocks
