"""Search by mode, narrowed to the document versions that were valid on a date."""

from __future__ import annotations

from collections.abc import Mapping

from kg_poc.docint.ports import DocReader
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.ports import Retriever


class SearchService:
    """Searches the chunks in one of several modes."""

    def __init__(self, docs: DocReader, retrievers: Mapping[str, Retriever], default: str = "rerank") -> None:
        """Create the search service."""
        self._docs = docs
        self._retrievers = dict(retrievers)
        self._default = default

    @property
    def modes(self) -> list[str]:
        """Return the names of the search modes."""
        return list(self._retrievers)

    def search(self, query: str, *, mode: str | None = None, limit: int = 5, as_of: str | None = None) -> list[Hit]:
        """Search with one mode, optionally as of a date."""
        chosen = mode or self._default
        retriever = self._retrievers.get(chosen)
        if retriever is None:
            raise ValueError(f"unknown search mode '{chosen}'; use one of {', '.join(self._retrievers)}")
        if not query.strip():
            raise ValueError("a search needs a question")
        doc_ids = frozenset(d.id for d in self._docs.documents(as_of)) if as_of else None
        return retriever.search(query, limit, SearchFilter(doc_ids))
