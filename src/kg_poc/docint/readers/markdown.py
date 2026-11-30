"""Markdown reader: headings, paragraphs, lists, pipe tables, code, equations and HTML comments as typed blocks.

HTML comments are kept as hidden comment blocks (labeled, so they can be filtered out of answers). A comment of the
form ``<!-- page N -->`` starts page N, which lets a plain file carry page numbers for citations.
"""

from __future__ import annotations

import re
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_PAGE = re.compile(r"^<!--\s*page\s+(\d+)\s*-->\s*$", re.IGNORECASE)
_COMMENT = re.compile(r"^<!--\s*(.*?)\s*-->\s*$")


def _cells(line: str) -> tuple[str, ...]:
    """Split a table row into its cells."""
    return tuple(c.strip() for c in line.strip().strip("|").split("|"))


class MarkdownBlockReader:
    """Reader for Markdown block files."""

    name = "markdown"
    file_types = frozenset({"markdown"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        return ReadResult(tuple(parse_markdown(path.read_text(encoding="utf-8-sig"), self.name)))


def parse_markdown(text: str, parser: str = "markdown") -> list[Block]:  # noqa: PLR0912, PLR0915 - one line-by-line scan
    """Parse Markdown text into blocks."""
    lines = text.splitlines()
    blocks: list[Block] = []
    page = 1
    i = 0

    def add(kind: BlockKind, body: str, **kw: object) -> None:
        blocks.append(Block(kind, body, page=page, parser=parser, **kw))  # type: ignore[arg-type]

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif m := _PAGE.match(line.strip()):
            page = int(m.group(1))
            i += 1
        elif m := _COMMENT.match(line.strip()):
            add(BlockKind.COMMENT, m.group(1))
            i += 1
        elif m := _HEADING.match(line):
            add(BlockKind.HEADING, m.group(2), level=len(m.group(1)))
            i += 1
        elif line.strip().startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            add(BlockKind.CODE, "\n".join(lines[i + 1 : j]))
            i = j + 1
        elif line.strip() == "$$":
            j = i + 1
            while j < len(lines) and lines[j].strip() != "$$":
                j += 1
            add(BlockKind.EQUATION, " ".join(s.strip() for s in lines[i + 1 : j]))
            i = j + 1
        elif "|" in line and i + 1 < len(lines) and _TABLE_SEP.match(lines[i + 1]):
            j = i + 2
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                j += 1
            rows = (_cells(line), *(_cells(r) for r in lines[i + 2 : j]))
            add(BlockKind.TABLE, "\n".join(" | ".join(r) for r in rows), rows=rows)
            i = j
        elif _LIST.match(line):
            j = i
            while j < len(lines) and (_LIST.match(lines[j]) or (lines[j].startswith("  ") and lines[j].strip())):
                j += 1
            add(BlockKind.LIST, "\n".join(s.rstrip() for s in lines[i:j]))
            i = j
        else:
            j = i
            while j < len(lines) and lines[j].strip() and not _starts_block(lines, j):
                j += 1
            add(BlockKind.PARAGRAPH, " ".join(s.strip() for s in lines[i:j]))
            i = j
    return blocks


def _starts_block(lines: list[str], j: int) -> bool:
    """Return whether the line starts a new block."""
    line = lines[j]
    if j == 0:
        return False
    return bool(
        _HEADING.match(line)
        or _LIST.match(line)
        or line.strip().startswith(("```", "<!--"))
        or line.strip() == "$$"
        or ("|" in line and j + 1 < len(lines) and _TABLE_SEP.match(lines[j + 1]))
    )
