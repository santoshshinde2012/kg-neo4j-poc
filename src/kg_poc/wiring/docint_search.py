"""Wiring for chunk search: embedder, retrievers and the indexer."""

from __future__ import annotations

from dataclasses import dataclass

from kg_poc.adapters.docint.ollama_embedder import OllamaChunkEmbedder
from kg_poc.config import Settings
from kg_poc.docint.ports import DocStore
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.evaluation import Variants
from kg_poc.docint.search.indexing import ChunkIndexer
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.ports import ChunkBackend, ChunkEmbedder, ChunkVectors, Retriever
from kg_poc.docint.search.rerank import OverlapReranker
from kg_poc.docint.search.retrievers import FusedRetriever, KeywordRetriever, RerankedRetriever, VectorRetriever
from kg_poc.docint.search.service import SearchService


@dataclass
class SearchServices:
    """Search over the stored chunks: the indexer that embeds them and the service that answers by mode."""

    indexer: ChunkIndexer
    service: SearchService
    variants: Variants  # the same strategies with and without the where-am-I line, for the measurement
    docs: DocStore


def embedder_for(settings: Settings) -> ChunkEmbedder:
    """The hashing embedder, or an Ollama embedding model when KG_EMBED_MODEL is set."""
    if settings.embed_model:
        return OllamaChunkEmbedder(settings.ollama_url, settings.embed_model)
    return HashingChunkEmbedder()


def retrievers_for(backend: ChunkBackend, embedder: ChunkEmbedder) -> dict[str, Retriever]:
    """Keyword, vector, both fused by reciprocal rank, and the fused list re-ranked."""
    keyword = KeywordRetriever(backend)
    vector = VectorRetriever(embedder, backend)
    hybrid = FusedRetriever([vector, keyword])
    return {
        "keyword": keyword,
        "vector": vector,
        "hybrid": hybrid,
        "rerank": RerankedRetriever(hybrid, OverlapReranker()),
    }


def build_search_services(settings: Settings, docs: DocStore, backend: ChunkBackend) -> SearchServices:
    """Connect the chunk indexes and the search service."""
    embedder = embedder_for(settings)

    def variants(with_context: bool) -> dict[str, Retriever]:
        index = InMemoryChunkIndex(docs, use_context=with_context)
        chunks = [c for d in docs.documents() for c in docs.chunks(d.id) if not c.hidden]
        index.store({c.id: embedder.embed(c.indexed_text if with_context else c.text) for c in chunks})
        return retrievers_for(index, embedder)

    vectors: ChunkVectors = backend
    return SearchServices(
        ChunkIndexer(docs, vectors, embedder),
        SearchService(docs, retrievers_for(backend, embedder)),
        variants,
        docs,
    )
