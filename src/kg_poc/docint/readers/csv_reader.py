"""CSV and TSV: one table whose first row is the header. The whole table is kept as data; search sees a summary."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from kg_poc.docint.model import Block, BlockKind, ReadResult
from kg_poc.docint.readers.decoding import read_text


def _delimiter(text: str, default: str) -> str:
    """The separator that appears most in the header line; the file type's usual one when there is no clear winner."""
    header = text.lstrip().split("\n", 1)[0]
    best = max(",;\t|", key=lambda d: (header.count(d), d == default))
    return best if header.count(best) else default


class DelimitedTableReader:
    """Reader for delimited table files."""

    name = "delimited-table"
    file_types = frozenset({"csv", "tsv"})

    def read(self, path: Path) -> ReadResult:
        """Read the file into typed blocks."""
        text = read_text(path)
        default = "\t" if path.suffix.lower() == ".tsv" else ","
        rows = tuple(
            tuple(c.strip() for c in row)
            for row in csv.reader(io.StringIO(text), delimiter=_delimiter(text, default))
            if any(c.strip() for c in row)
        )
        if len(rows) < 2:
            return ReadResult((), ("a table needs a header row and at least one data row",))
        width = len(rows[0])
        ragged = sum(len(r) != width for r in rows)
        warnings = (f"{ragged} row(s) do not have {width} columns",) if ragged else ()
        return ReadResult(
            (Block(BlockKind.TABLE, "\n".join(" | ".join(r) for r in rows), rows=rows, parser=self.name),), warnings
        )
