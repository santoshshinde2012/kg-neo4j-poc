"""Integrity rules for a corpus, enforced in code because Community has no existence constraints.

The second article suggests Enterprise existence constraints for rules such as "every Chunk must have a page". Neo4j
Community cannot enforce those, so the same rules run as a check after every write, in memory and in Neo4j.
"""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.model import Artifact, Chunk, DocumentRecord, Section

RULES = (
    "every Chunk has a page, a section and a context line",
    "every Section belongs to a Document",
    "every Table, Figure and Form has a page and a summary chunk",
    "chunks of a document are linked by NEXT in reading order",
)


def find_problems(
    documents: Sequence[DocumentRecord],
    sections: Sequence[Section],
    chunks: Sequence[Chunk],
    artifacts: Sequence[Artifact],
    next_links: int,
) -> list[str]:
    """Return the broken links in the documents, sections, chunks and artifacts."""
    doc_ids = {d.id for d in documents}
    section_ids = {s.id for s in sections}
    chunk_ids = {c.id for c in chunks}
    found: list[str] = []
    found.extend(f"chunk {c.id} has no page" for c in chunks if c.page < 1)
    found.extend(f"chunk {c.id} has no section" for c in chunks if c.section_id not in section_ids)
    found.extend(f"chunk {c.id} has no context line" for c in chunks if not c.context_line.strip())
    found.extend(f"section {s.id} has no document" for s in sections if s.doc_id not in doc_ids)
    found.extend(f"{a.kind.lower()} {a.id} has no page" for a in artifacts if a.page < 1)
    found.extend(f"{a.kind.lower()} {a.id} has no summary chunk" for a in artifacts if a.chunk_id not in chunk_ids)
    expected = len(chunks) - len({c.doc_id for c in chunks})
    if next_links != expected:
        found.append(f"expected {expected} NEXT links in reading order, found {next_links}")
    return found
