"""JSON and XML: leaf values become a two-column table of path and value. Lists of records become a table of records."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.decoding import read_text

_MAX_ROWS = 20_000


def _flatten(value: object, prefix: str = "") -> list[tuple[str, str]]:
    """Flatten nested data into key and value pairs."""
    if isinstance(value, dict):
        return [kv for k, v in value.items() for kv in _flatten(v, f"{prefix}.{k}" if prefix else str(k))]
    if isinstance(value, list):
        return [kv for i, v in enumerate(value) for kv in _flatten(v, f"{prefix}[{i}]")]
    return [(prefix or "value", "" if value is None else str(value))]


def _records(value: object) -> tuple[tuple[str, ...], ...] | None:
    """Turn a list of records into table rows."""
    if not (isinstance(value, list) and value and all(isinstance(r, dict) for r in value)):
        return None
    columns = list(dict.fromkeys(k for r in value for k in r))
    if any(isinstance(v, dict | list) for r in value for v in r.values()):
        return None
    return (tuple(columns), *(tuple("" if r.get(c) is None else str(r.get(c)) for c in columns) for r in value))


def _table(rows: tuple[tuple[str, ...], ...], parser: str) -> Block:
    """Build a table block from rows."""
    return Block(BlockKind.TABLE, "\n".join(" | ".join(r) for r in rows), rows=rows, parser=parser)


class JsonReader:
    """Reader for JSON files."""

    name = "json"
    file_types = frozenset({"json"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        value = json.loads(read_text(path))
        records = _records(value)
        pairs = _flatten(value)[:_MAX_ROWS]
        rows = records or (("path", "value"), *pairs)
        return ReadResult((_table(rows, self.name),))


class XmlReader:
    """Reader for XML files."""

    name = "xml"
    file_types = frozenset({"xml"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        text = read_text(path)
        if re.search(r"<!(DOCTYPE|ENTITY)", text, re.IGNORECASE):
            return ReadResult((), ("XML with a DTD or entity declaration is refused (entity expansion attacks)",))
        root = ET.fromstring(text)  # noqa: S314 - screened above
        pairs: list[tuple[str, str]] = []

        def walk(node: ET.Element, trail: str) -> None:
            tag = re.sub(r"^\{.*?\}", "", node.tag)
            here = f"{trail}/{tag}"
            pairs.extend((f"{here}@{k}", v) for k, v in node.attrib.items())
            text = (node.text or "").strip()
            if text:
                pairs.append((here, text))
            for child in node:
                walk(child, here)

        walk(root, "")
        return ReadResult((_table((("path", "value"), *pairs[:_MAX_ROWS]), self.name),))
