"""Builds the entity graph from a corpus store and keeps it correct when people decide or undo."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import replace

from kg_poc.docint.graph.checker import LOW_CONFIDENCE, OntologyChecker
from kg_poc.docint.graph.model import (
    Decision,
    Dropped,
    ExtractedRelation,
    ExtractionError,
    Fact,
    GraphBuild,
    Mention,
    ReviewPair,
    SameAs,
)
from kg_poc.docint.graph.ports import EntityResolver, Extractor, GraphReader, GraphWriter, ReferenceLinker
from kg_poc.docint.graph.resolution.state import entity_id, pair_id
from kg_poc.docint.ports import DocStore


class GraphService:
    def __init__(
        self,
        docs: DocStore,
        reader: GraphReader,
        writer: GraphWriter,
        *,
        extractor: Extractor,
        checker: OntologyChecker,
        resolver: EntityResolver,
        linker: ReferenceLinker,
    ) -> None:
        self._docs = docs
        self._reader = reader
        self._writer = writer
        self._extractor = extractor
        self._checker = checker
        self._resolver = resolver
        self._linker = linker

    def build(self) -> GraphBuild:
        """Extract from every chunk that is not hidden, check, resolve and publish. Rebuilding changes nothing."""
        documents = self._docs.documents()
        if not documents:
            raise ValueError("the corpus is empty (run ./run.sh docs ingest first)")
        previous = self._reader.load()
        run_id = self._run_id(documents_key="|".join(d.id + d.sha256 for d in documents))
        chunks = [c for d in documents for c in self._docs.chunks(d.id) if not c.hidden]
        mentions: list[Mention] = []
        facts: list[Fact] = []
        dropped: list[Dropped] = []
        hits_before = getattr(self._extractor, "hits", 0)
        for chunk in chunks:
            try:
                raw = self._extractor.extract(chunk.text, chunk.context_line)
            except ExtractionError as exc:
                dropped.append(Dropped("the whole chunk", f"extractor failed: {exc}", chunk.id))
                continue
            result, removed = self._checker.check(raw, chunk.id)
            dropped += removed
            mentions += [
                Mention(
                    id=f"{run_id}:{chunk.id}:{i}",
                    chunk_id=chunk.id,
                    doc_id=chunk.doc_id,
                    name=e.name.strip(),
                    label=e.label,
                    confidence=e.confidence,
                    sentence=e.sentence,
                    run_id=run_id,
                    extractor=self._extractor.name,
                    low_confidence=e.confidence < LOW_CONFIDENCE,
                    ids=e.ids,
                    entity_id=entity_id(e.label, e.name),
                )
                for i, e in enumerate(result.entities)
            ]
            facts += self._facts(result.relations, chunk.id, chunk.doc_id, run_id)
        sections = [s for d in documents for s in self._docs.sections(d.id)]
        refs, unresolved = self._linker.link(chunks, sections, documents)
        entities, same_as, review = self._resolver.resolve(mentions, previous.decisions)
        build = GraphBuild(
            run_id=run_id,
            mentions=tuple(mentions),
            entities=tuple(entities),
            same_as=tuple(same_as) + tuple(s for s in previous.same_as if s.status == "undone"),
            review=tuple(self._closed(review, previous.decisions, previous.review)),
            decisions=previous.decisions,
            facts=tuple(facts),
            refs=tuple(refs),
            dropped=tuple(dropped),
            unresolved=tuple(unresolved),
            extractor=self._extractor.name,
            cache_hits=getattr(self._extractor, "hits", 0) - hits_before,
        )
        self._writer.write(build)
        return build

    def decide(self, a_id: str, b_id: str, verdict: str) -> GraphBuild:
        """A person's answer about a pair. It is stored and wins over every later automatic decision."""
        if verdict not in ("same", "different"):
            raise ValueError("the answer must be 'same' or 'different'")
        current = self._reader.load()
        known = {e.id for e in current.entities}
        for side in (a_id, b_id):
            if side not in known:
                raise ValueError(f"no entity '{side}' (see ./run.sh docs graph review)")
        if a_id == b_id:
            raise ValueError("a pair needs two different entities")
        first, second = sorted((a_id, b_id))
        decisions = [d for d in current.decisions if (d.a_id, d.b_id) != (first, second)]
        decisions.append(Decision(first, second, verdict))
        return self._reresolve(current, decisions)

    def undo(self, same_as_id: str) -> GraphBuild:
        """Take back a merge. Both entities were never deleted, so only the link changes."""
        current = self._reader.load()
        link = next((s for s in current.same_as if s.id == same_as_id and s.status == "active"), None)
        if link is None:
            raise ValueError(f"no active SAME_AS link '{same_as_id}' (see ./run.sh docs graph show)")
        first, second = sorted((link.source_id, link.target_id))
        decisions = [d for d in current.decisions if (d.a_id, d.b_id) != (first, second)]
        decisions.append(Decision(first, second, "different"))
        return self._reresolve(current, decisions, undone=replace(link, status="undone"))

    def _reresolve(self, current: GraphBuild, decisions: list[Decision], undone: SameAs | None = None) -> GraphBuild:
        entities, same_as, review = self._resolver.resolve(current.mentions, decisions)
        old_undone = tuple(s for s in current.same_as if s.status == "undone" and (undone is None or s.id != undone.id))
        extra = (undone,) if undone is not None else ()
        build = replace(
            current,
            entities=tuple(entities),
            same_as=tuple(same_as) + old_undone + tuple(extra),
            review=tuple(self._closed(review, decisions, current.review)),
            decisions=tuple(decisions),
        )
        self._writer.write(build)
        return build

    @staticmethod
    def _closed(
        open_pairs: Sequence[ReviewPair], decisions: Sequence[Decision], earlier: Sequence[ReviewPair]
    ) -> list[ReviewPair]:
        """Pairs a person answered stay in the queue as closed, so the history shows who decided what."""
        answered = {pair_id(d.a_id, d.b_id) for d in decisions}
        keep = [r for r in open_pairs if r.id not in answered]
        keep += [replace(r, status="closed") for r in earlier if r.id in answered]
        return keep

    @staticmethod
    def _facts(relations: Sequence[ExtractedRelation], chunk_id: str, doc_id: str, run_id: str) -> list[Fact]:
        facts: list[Fact] = []
        for r in relations:
            src = entity_id(r.source_label, r.source)
            dst = entity_id(r.target_label, r.target)
            facts.append(
                Fact(
                    id=f"{run_id}:{chunk_id}:{r.type}:{src}>{dst}",
                    source_id=src,
                    target_id=dst,
                    type=r.type,
                    related_kind=r.related_kind,
                    confidence=r.confidence,
                    sentence=r.sentence,
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    run_id=run_id,
                    low_confidence=r.confidence < LOW_CONFIDENCE,
                )
            )
        return facts

    def _run_id(self, documents_key: str) -> str:
        digest = hashlib.sha256(f"{self._extractor.name}|{self._extractor.prompt_version}|{documents_key}".encode())
        return f"graph-{digest.hexdigest()[:10]}"
