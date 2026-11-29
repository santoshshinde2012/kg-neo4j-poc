"""Ports of search. A retriever answers a question with ranked chunks; the pieces under it are small and swappable."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from kg_poc.docint.search.model import Hit, SearchFilter


class ChunkEmbedder(Protocol):
    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""
        ...

    @property
    def dimensions(self) -> int: ...

    def embed(self, text: str) -> tuple[float, ...]: ...


class ChunkVectors(Protocol):
    """Where vectors are kept."""

    def ensure_index(self, dimensions: int) -> None: ...

    def store(self, vectors: Mapping[str, tuple[float, ...]]) -> None: ...

    def reset_all(self) -> None: ...


class ChunkSearcher(Protocol):
    """The two basic lookups a store can do. Fusion and re-ranking are built on top of them."""

    def vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]: ...

    def text_hits(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]: ...


class ChunkBackend(ChunkVectors, ChunkSearcher, Protocol):
    """A store that keeps vectors and can search them and the text: one implementation per backend."""


class Retriever(Protocol):
    @property
    def name(self) -> str: ...

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]: ...


class Reranker(Protocol):
    @property
    def name(self) -> str: ...

    def rerank(self, query: str, hits: Sequence[Hit]) -> list[Hit]: ...
