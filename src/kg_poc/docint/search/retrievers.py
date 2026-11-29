"""The retrievers: vector, keyword, fused by reciprocal rank, and re-ranked."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.ports import ChunkEmbedder, ChunkSearcher, Reranker, Retriever

RRF_K = 60  # the usual constant: a rank-1 hit is worth little more than a rank-5 hit, so no single list dominates
FUSION_DEPTH = 20


class VectorRetriever:
    name = "vector"

    def __init__(self, embedder: ChunkEmbedder, searcher: ChunkSearcher) -> None:
        self._embedder = embedder
        self._searcher = searcher

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        return self._searcher.vector_hits(self._embedder.embed(query), limit, flt)


class KeywordRetriever:
    name = "keyword"

    def __init__(self, searcher: ChunkSearcher) -> None:
        self._searcher = searcher

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        return self._searcher.text_hits(query, limit, flt)


class FusedRetriever:
    """Reciprocal rank fusion: each list gives a chunk 1 / (k + rank); the sums decide. Scores of different kinds
    (cosine, BM25) never have to be compared."""

    name = "hybrid"

    def __init__(self, retrievers: Sequence[Retriever], k: int = RRF_K, depth: int = FUSION_DEPTH) -> None:
        self._retrievers = tuple(retrievers)
        self._k = k
        self._depth = depth

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        scores: dict[str, float] = {}
        found: dict[str, Hit] = {}
        sources: dict[str, list[tuple[str, int]]] = {}
        for retriever in self._retrievers:
            for rank, hit in enumerate(retriever.search(query, self._depth, flt), start=1):
                cid = hit.chunk.id
                scores[cid] = scores.get(cid, 0.0) + 1.0 / (self._k + rank)
                found.setdefault(cid, hit)
                sources.setdefault(cid, []).append((retriever.name, rank))
        ranked = sorted(scores, key=lambda c: (-scores[c], c))[:limit]
        return [Hit(found[c].chunk, round(scores[c], 6), tuple(sources[c])) for c in ranked]


class RerankedRetriever:
    """Takes a wider pool from another retriever and puts it in a better order."""

    def __init__(self, inner: Retriever, reranker: Reranker, pool: int = FUSION_DEPTH, name: str = "rerank") -> None:
        self._inner = inner
        self._reranker = reranker
        self._pool = pool
        self.name = name

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        return self._reranker.rerank(query, self._inner.search(query, max(self._pool, limit), flt))[:limit]
