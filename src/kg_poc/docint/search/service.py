"""Search by mode, narrowed to the document versions that were valid on a date."""

from __future__ import annotations

from collections.abc import Mapping

from kg_poc.docint.access import Scope
from kg_poc.docint.ports import DocReader
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.ports import Retriever
from kg_poc.telemetry import Telemetry


class SearchService:
    """Searches the chunks in one of several modes."""

    def __init__(
        self,
        docs: DocReader,
        retrievers: Mapping[str, Retriever],
        default: str = "rerank",
        telemetry: Telemetry | None = None,
    ) -> None:
        """Create the search service; every search is traced through ``telemetry`` (a no-op unless KG_OTEL is on)."""
        self._docs = docs
        self._retrievers = dict(retrievers)
        self._default = default
        self._telemetry = telemetry or Telemetry()

    @property
    def modes(self) -> list[str]:
        """Return the names of the search modes."""
        return list(self._retrievers)

    def search(
        self,
        query: str,
        *,
        mode: str | None = None,
        limit: int = 5,
        as_of: str | None = None,
        scope: Scope | None = None,
    ) -> list[Hit]:
        """Search with one mode, optionally as of a date and within what a requester may read.

        With a scope, only chunks of the documents it permits can be found. Without one the search is not narrowed:
        that is for trusted code such as the indexer's checks; every question from a person passes a scope.
        """
        chosen = mode or self._default
        retriever = self._retrievers.get(chosen)
        if retriever is None:
            raise ValueError(f"unknown search mode '{chosen}'; use one of {', '.join(self._retrievers)}")
        if not query.strip():
            raise ValueError("a search needs a question")
        doc_ids = frozenset(d.id for d in self._docs.documents(as_of)) if as_of else None
        if scope is not None:
            doc_ids = scope.allowed if doc_ids is None else doc_ids & scope.allowed
        if doc_ids is not None and not doc_ids:
            return []  # nothing may be read (or nothing was valid then): no index is touched
        with self._telemetry.retrieval(limit, chosen):
            return retriever.search(query, limit, SearchFilter(doc_ids))
