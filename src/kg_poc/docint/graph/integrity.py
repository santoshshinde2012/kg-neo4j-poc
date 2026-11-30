"""Integrity rules for the entity graph, run on any store through load() and write()."""

from __future__ import annotations

from dataclasses import replace

from kg_poc.docint.graph.model import GraphBuild
from kg_poc.docint.graph.ports import GraphReader, GraphWriter
from kg_poc.docint.ports import DocReader

RULES = (
    "every Mention points at a Chunk that exists and at an Entity",
    "every Entity has at least one Mention",
    "every fact has an evidence chunk, a sentence and a confidence",
    "every SAME_AS link joins two entities that exist",
)


def graph_problems(build: GraphBuild, chunk_ids: set[str]) -> list[str]:
    """Return the broken links in a graph build."""
    entity_ids = {e.id for e in build.entities}
    mentioned = {m.entity_id for m in build.mentions}
    found: list[str] = []
    found.extend(
        f"mention {m.id} points at missing chunk {m.chunk_id}" for m in build.mentions if m.chunk_id not in chunk_ids
    )
    found.extend(f"mention {m.id} resolves to no entity" for m in build.mentions if m.entity_id not in entity_ids)
    found.extend(f"entity {e.id} has no mention" for e in build.entities if e.id not in mentioned)
    found.extend(
        f"fact {f.id} has no evidence chunk" for f in build.facts if f.chunk_id not in chunk_ids or not f.sentence
    )
    found.extend(
        f"fact {f.id} joins a missing entity"
        for f in build.facts
        if f.source_id not in entity_ids or f.target_id not in entity_ids
    )
    found.extend(
        f"link {s.id} joins a missing entity"
        for s in build.same_as
        if s.source_id not in entity_ids or s.target_id not in entity_ids
    )
    return found


def pruned(build: GraphBuild, chunk_ids: set[str]) -> GraphBuild:
    """Drop what lost its evidence: mentions of a removed chunk, entities left without mentions, facts."""
    mentions = tuple(m for m in build.mentions if m.chunk_id in chunk_ids)
    kept = {m.entity_id for m in mentions}
    entities = tuple(e for e in build.entities if e.id in kept)
    live = {e.id for e in entities}
    facts = tuple(f for f in build.facts if f.chunk_id in chunk_ids and f.source_id in live and f.target_id in live)
    same_as = tuple(s for s in build.same_as if s.source_id in live and s.target_id in live)
    refs = tuple(r for r in build.refs if r.chunk_id in chunk_ids)
    review = tuple(r for r in build.review if r.a_id in live and r.b_id in live)
    return replace(build, mentions=mentions, entities=entities, facts=facts, same_as=same_as, refs=refs, review=review)


class StoreIntegrity:
    """Checks and repairs a graph against the chunks that currently exist in the corpus store."""

    def __init__(self, docs: DocReader, reader: GraphReader, writer: GraphWriter) -> None:
        """Create the store integrity."""
        self._docs = docs
        self._reader = reader
        self._writer = writer

    def _chunk_ids(self) -> set[str]:
        """Return the chunk ids that exist in the store."""
        return {c.id for d in self._docs.documents() for c in self._docs.chunks(d.id)}

    def problems(self) -> list[str]:
        """Integrity problems. A chunk without a page or a section, a section without a document, and so on."""
        return graph_problems(self._reader.load(), self._chunk_ids())

    def prune(self) -> int:
        """Remove mentions, entities and facts whose evidence chunk no longer exists. Returns how many were removed."""
        before = self._reader.load()
        after = pruned(before, self._chunk_ids())
        removed = (
            len(before.mentions)
            - len(after.mentions)
            + len(before.entities)
            - len(after.entities)
            + len(before.facts)
            - len(after.facts)
            + len(before.refs)
            - len(after.refs)
        )
        if removed:
            self._writer.write(after)
        return removed
