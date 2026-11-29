"""In-memory vectors and full-text over the stored chunks. Used by tests, ``--offline`` and the measurement of what the
where-am-I line adds (it can index the text with or without that line)."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping

from kg_poc.docint.model import Chunk
from kg_poc.docint.ports import DocStore
from kg_poc.docint.search.model import Hit, SearchFilter, tokens


class InMemoryChunkIndex:
    def __init__(self, docs: DocStore, *, use_context: bool = True, k1: float = 1.2, b: float = 0.75) -> None:
        self._docs = docs
        self._use_context = use_context
        self._k1 = k1
        self._b = b
        self._vectors: dict[str, tuple[float, ...]] = {}

    # ---- ChunkVectors -------------------------------------------------------------------------------------------
    def ensure_index(self, dimensions: int) -> None:
        """Nothing to create in memory."""

    def store(self, vectors: Mapping[str, tuple[float, ...]]) -> None:
        self._vectors.update(vectors)

    def reset_all(self) -> None:
        self._vectors.clear()

    # ---- ChunkSearcher ------------------------------------------------------------------------------------------
    def _chunks(self, flt: SearchFilter) -> list[Chunk]:
        return [c for d in self._docs.documents() for c in self._docs.chunks(d.id) if flt.allows(c)]

    def vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]:
        scored = [
            Hit(c, round(sum(a * b for a, b in zip(vector, self._vectors[c.id], strict=True)), 6))
            for c in self._chunks(flt)
            if c.id in self._vectors
        ]
        return sorted((h for h in scored if h.score > 0), key=lambda h: (-h.score, h.chunk.id))[:limit]

    def text_hits(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        wanted = set(tokens(query))
        chunks = self._chunks(flt)
        if not wanted or not chunks:
            return []
        docs = [Counter(tokens(c.indexed_text if self._use_context else c.text)) for c in chunks]
        average = sum(sum(d.values()) for d in docs) / len(docs) or 1.0
        frequency = Counter(t for d in docs for t in wanted if t in d)
        hits: list[Hit] = []
        for chunk, counts in zip(chunks, docs, strict=True):
            length = sum(counts.values()) or 1
            score = 0.0
            for term in wanted & counts.keys():
                idf = math.log(1 + (len(docs) - frequency[term] + 0.5) / (frequency[term] + 0.5))
                tf = counts[term]
                score += idf * tf * (self._k1 + 1) / (tf + self._k1 * (1 - self._b + self._b * length / average))
            if score > 0:
                hits.append(Hit(chunk, round(score, 6)))
        return sorted(hits, key=lambda h: (-h.score, h.chunk.id))[:limit]
