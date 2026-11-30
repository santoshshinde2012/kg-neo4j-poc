"""Embeds the chunks and stores the vectors, with the name of the model on every chunk."""

from __future__ import annotations

from dataclasses import dataclass

from kg_poc.docint.ports import DocStore
from kg_poc.docint.search.ports import ChunkEmbedder, ChunkVectors


@dataclass(frozen=True, slots=True)
class IndexReport:
    """What indexing stored: chunks, vectors and the model used."""

    embedded: int
    skipped_hidden: int
    model: str
    dimensions: int


class ChunkIndexer:
    """Embeds the chunks and stores the vectors."""

    def __init__(
        self, docs: DocStore, vectors: ChunkVectors, embedder: ChunkEmbedder, *, with_context: bool = True
    ) -> None:
        """Create the chunk indexer."""
        self._docs = docs
        self._vectors = vectors
        self._embedder = embedder
        self._with_context = with_context

    def index_all(self) -> IndexReport:
        """Embed every chunk that may be searched. Hidden chunks (comments, notes, tracked changes) are not embedded."""
        self._vectors.ensure_index(self._embedder.dimensions)
        documents = self._docs.documents()
        chunks = [c for d in documents for c in self._docs.chunks(d.id)]
        searchable = [c for c in chunks if not c.hidden]
        self._vectors.store(
            {c.id: self._embedder.embed(c.indexed_text if self._with_context else c.text) for c in searchable}
        )
        self._docs.mark_embedded(self._embedder.name, [c.id for c in searchable])
        return IndexReport(
            len(searchable), len(chunks) - len(searchable), self._embedder.name, self._embedder.dimensions
        )
