"""Ports of search. A retriever answers a question with ranked chunks; the pieces under it are small and swappable."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from typing import Protocol

from kg_poc.docint.search.model import Hit, SearchFilter


class ChunkEmbedder(Protocol):
    """Port for the chunk embedder."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        ...

    @property
    def dimensions(self) -> int:
        """Return the length of the embedding vectors."""

    def embed(self, text: str) -> tuple[float, ...]:
        """Turn the text into an embedding vector."""


class ChunkVectors(Protocol):
    """Where vectors are kept."""

    def ensure_index(self, dimensions: int) -> None:
        """Create the vector index for vectors of this length, when the store has one."""

    def store(self, vectors: Mapping[str, tuple[float, ...]]) -> None:
        """Store the embedding vectors by chunk id."""

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""


class ChunkSearcher(Protocol):
    """The two basic lookups a store can do. Fusion and re-ranking are built on top of them."""

    def vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]:
        """Return the chunks nearest to the vector, honoring the filter."""

    def text_hits(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        """Return the chunks that best match the words, honoring the filter."""


class ExactVectorSearch(Protocol):
    """An exhaustive nearest-neighbor search: the ground truth an approximate (quantized) index is measured against."""

    def exact_vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]:
        """Return the chunks nearest to the vector by comparing it with every stored vector, honoring the filter."""
        ...

    def index_config(self) -> Mapping[str, str]:
        """Describe the vector index (quantization and search expansion), for the recall report."""
        ...


class ChunkBackend(ChunkVectors, ChunkSearcher, ExactVectorSearch, Protocol):
    """A store that keeps vectors and can search them and the text: one implementation per backend."""


class Retriever(Protocol):
    """Port for the retriever."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:
        """Return the best hits for the query."""


class Reranker(Protocol):
    """Port for the step that reorders hits for a query."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    def rerank(self, query: str, hits: Sequence[Hit]) -> list[Hit]:
        """Reorder the hits for the query."""


class RetrievalTracer(Protocol):
    """Port for tracing searches: a span and a duration per search, never the query text."""

    def retrieval(self, top_k: int, mode: str) -> AbstractContextManager[None]:
        """Trace one search while the context is open."""


class NoTracing:
    """The default tracer: records nothing."""

    def retrieval(self, top_k: int, mode: str) -> AbstractContextManager[None]:  # noqa: ARG002 - the port's signature
        """Do nothing for the length of the search."""
        return nullcontext()
