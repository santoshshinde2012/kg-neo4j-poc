"""Integrity rules for a corpus, enforced in code because Community has no existence constraints.

Enterprise existence constraints would enforce rules such as "every Chunk must have a page". Neo4j
Community cannot enforce those, so the same rules run as a check after every write, in memory and in Neo4j.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from kg_poc.docint.model import Artifact, Chunk, DocumentRecord, Section

RULES = (
    "every Chunk has a page, a section and a context line",
    "every Section belongs to a Document",
    "every Table, Figure and Form has a page and a summary chunk",
    "chunks of a document are linked by NEXT in reading order",
)


@dataclass(frozen=True, slots=True)
class _Rule:
    """One integrity rule: the items it looks at, which of them are broken, and the line printed for each."""

    items: Sequence[Any]
    broken: Callable[[Any], bool]
    message: Callable[[Any], str]


def find_problems(
    documents: Sequence[DocumentRecord],
    sections: Sequence[Section],
    chunks: Sequence[Chunk],
    artifacts: Sequence[Artifact],
    next_links: int,
) -> list[str]:
    """Return the broken links in the documents, sections, chunks and artifacts. A new check is one more rule."""
    doc_ids = {d.id for d in documents}
    section_ids = {s.id for s in sections}
    chunk_ids = {c.id for c in chunks}
    rules = (
        _Rule(chunks, lambda c: c.page < 1, lambda c: f"chunk {c.id} has no page"),
        _Rule(chunks, lambda c: c.section_id not in section_ids, lambda c: f"chunk {c.id} has no section"),
        _Rule(chunks, lambda c: not c.context_line.strip(), lambda c: f"chunk {c.id} has no context line"),
        _Rule(sections, lambda s: s.doc_id not in doc_ids, lambda s: f"section {s.id} has no document"),
        _Rule(artifacts, lambda a: a.page < 1, lambda a: f"{a.kind.lower()} {a.id} has no page"),
        _Rule(
            artifacts,
            lambda a: a.chunk_id not in chunk_ids,
            lambda a: f"{a.kind.lower()} {a.id} has no summary chunk",
        ),
    )
    found = [rule.message(item) for rule in rules for item in rule.items if rule.broken(item)]
    expected = len(chunks) - len({c.doc_id for c in chunks})
    if next_links != expected:
        found.append(f"expected {expected} NEXT links in reading order, found {next_links}")
    return found
