"""Builds the entity graph from a corpus store.

Reading chunks is ``ChunkHarvester``; people's decisions are ``MergeCuration``; this class sequences the build and
publishes it.
"""

from __future__ import annotations

import hashlib

from kg_poc.docint.graph.curation import MergeCuration, closed_pairs
from kg_poc.docint.graph.harvest import ChunkHarvester
from kg_poc.docint.graph.model import GraphBuild
from kg_poc.docint.graph.ports import EntityResolver, Extractor, GraphReader, GraphWriter, ReferenceLinker
from kg_poc.docint.ports import DocReader


class GraphService:
    """Builds the entity graph: harvest, resolve, link references and store."""

    def __init__(
        self,
        docs: DocReader,
        reader: GraphReader,
        writer: GraphWriter,
        *,
        extractor: Extractor,
        harvester: ChunkHarvester,
        resolver: EntityResolver,
        linker: ReferenceLinker,
        curation: MergeCuration,
    ) -> None:
        """Create the graph service."""
        self._docs = docs
        self._reader = reader
        self._writer = writer
        self._extractor = extractor
        self._harvester = harvester
        self._resolver = resolver
        self._linker = linker
        self._curation = curation

    def build(self) -> GraphBuild:
        """Extract from every chunk that is not hidden, check, resolve and publish. Rebuilding changes nothing."""
        documents = self._docs.documents()
        if not documents:
            raise ValueError("the corpus is empty (run ./run.sh docs ingest first)")
        previous = self._reader.load()
        run_id = self._run_id(documents_key="|".join(d.id + d.sha256 for d in documents))
        chunks = [c for d in documents for c in self._docs.chunks(d.id) if not c.hidden]
        hits_before = getattr(self._extractor, "hits", 0)
        found = self._harvester.harvest(chunks, run_id)
        sections = [s for d in documents for s in self._docs.sections(d.id)]
        refs, unresolved = self._linker.link(chunks, sections, documents)
        entities, same_as, review = self._resolver.resolve(list(found.mentions), previous.decisions)
        build = GraphBuild(
            run_id=run_id,
            mentions=found.mentions,
            entities=tuple(entities),
            same_as=tuple(same_as) + tuple(s for s in previous.same_as if s.status == "undone"),
            review=tuple(closed_pairs(review, previous.decisions, previous.review)),
            decisions=previous.decisions,
            facts=found.facts,
            refs=tuple(refs),
            dropped=found.dropped,
            unresolved=tuple(unresolved),
            extractor=self._extractor.name,
            cache_hits=getattr(self._extractor, "hits", 0) - hits_before,
        )
        self._writer.write(build)
        return build

    def decide(self, a_id: str, b_id: str, verdict: str) -> GraphBuild:
        """A person's answer about a pair. It is stored and wins over every later automatic decision."""
        return self._curation.decide(a_id, b_id, verdict)

    def undo(self, same_as_id: str) -> GraphBuild:
        """Take back a merge. Both entities were never deleted, so only the link changes."""
        return self._curation.undo(same_as_id)

    def _run_id(self, documents_key: str) -> str:
        """Build the id of an extraction run from the document set."""
        digest = hashlib.sha256(f"{self._extractor.name}|{self._extractor.prompt_version}|{documents_key}".encode())
        return f"graph-{digest.hexdigest()[:10]}"
