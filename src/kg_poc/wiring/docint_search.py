"""Wiring for chunk search: embedder, retrievers and the indexer."""

from __future__ import annotations

from dataclasses import dataclass

from kg_poc.docint.ports import DocStore
from kg_poc.docint.search.evaluation import Variants
from kg_poc.docint.search.indexing import ChunkIndexer
from kg_poc.docint.search.matching import IndexMatchedEmbedder, indexed_model
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.ports import ChunkBackend, ChunkEmbedder, ChunkVectors, Reranker, Retriever
from kg_poc.docint.search.recall import VectorRecall
from kg_poc.docint.search.retrievers import FusedRetriever, KeywordRetriever, RerankedRetriever, VectorRetriever
from kg_poc.docint.search.service import SearchService
from kg_poc.telemetry import Telemetry
from kg_poc.wiring.docint_models import ModelKit


@dataclass
class SearchServices:
    """Search over the stored chunks: the indexer that embeds them and the service that answers by mode."""

    indexer: ChunkIndexer
    service: SearchService
    variants: Variants  # the same strategies with and without the where-am-I line, for the measurement
    docs: DocStore
    recall: VectorRecall  # the vector index measured against an exhaustive search (`docs vector-recall`)


def retrievers_for(backend: ChunkBackend, embedder: ChunkEmbedder, reranker: Reranker) -> dict[str, Retriever]:
    """Keyword, vector, both fused by reciprocal rank, and the fused list re-ranked."""
    keyword = KeywordRetriever(backend)
    vector = VectorRetriever(embedder, backend)
    hybrid = FusedRetriever([vector, keyword])
    return {
        "keyword": keyword,
        "vector": vector,
        "hybrid": hybrid,
        "rerank": RerankedRetriever(hybrid, reranker),
    }


def build_search_services(docs: DocStore, backend: ChunkBackend, kit: ModelKit) -> SearchServices:
    """Connect the chunk indexes and the search service."""
    embedder = kit.embedder

    def variants(with_context: bool) -> dict[str, Retriever]:
        index = InMemoryChunkIndex(docs, use_context=with_context)
        chunks = [c for d in docs.documents() for c in docs.chunks(d.id) if not c.hidden]
        index.store({c.id: embedder.embed(c.indexed_text if with_context else c.text) for c in chunks})
        return retrievers_for(index, embedder, kit.reranker)

    vectors: ChunkVectors = backend
    questions = IndexMatchedEmbedder(embedder, kit.fallbacks, indexed_model(docs))
    return SearchServices(
        ChunkIndexer(docs, vectors, embedder),
        SearchService(docs, retrievers_for(backend, questions, kit.reranker), telemetry=Telemetry()),
        variants,
        docs,
        VectorRecall(questions, backend, backend),
    )
