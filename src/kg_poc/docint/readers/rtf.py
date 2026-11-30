"""Rich Text Format: control words are dropped, paragraphs and Unicode escapes are kept."""

from __future__ import annotations

import re
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.decoding import read_text

_SKIP_GROUPS = ("fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer", "*")
_TOKEN = re.compile(r"\\([a-z]+|\*)(-?\d+)? ?|\\'([0-9a-f]{2})|\\([\\{}])|([{}])|([^\\{}]+)", re.IGNORECASE)


def rtf_to_text(source: str) -> str:
    """Convert RTF source to plain text."""
    out: list[str] = []
    skip_depth = 0
    depth = 0
    for m in _TOKEN.finditer(source):
        word, number, hexcode, escaped, brace, plain = m.groups()
        if brace == "{":
            depth += 1
        elif brace == "}":
            depth -= 1
            if skip_depth and depth < skip_depth:
                skip_depth = 0
        elif word and word in _SKIP_GROUPS and not skip_depth:
            skip_depth = depth
        elif skip_depth:
            continue
        elif word in {"par", "line", "sect"}:
            out.append("\n")
        elif word == "tab":
            out.append("\t")
        elif word == "u" and number:
            out.append(chr(int(number) % 65536))
        elif hexcode:
            out.append(bytes.fromhex(hexcode).decode("cp1252", errors="replace"))
        elif escaped:
            out.append(escaped)
        elif plain:
            out.append(plain.replace("\r", "").replace("\n", ""))
    return "".join(out)


class RtfReader:
    """Reader for RTF files."""

    name = "rtf"
    file_types = frozenset({"rtf"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        text = rtf_to_text(read_text(path))
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
        return ReadResult(tuple(Block(BlockKind.PARAGRAPH, p, parser=self.name) for p in paragraphs))
