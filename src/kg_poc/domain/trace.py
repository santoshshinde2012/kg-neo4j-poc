"""A record of the database queries one command ran, so a reader can see exactly what Neo4j was asked."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class TracedQuery:
    """One recorded query with its text and timing."""

    statement: str
    parameters: dict[str, Any]
    rows: tuple[dict[str, Any], ...]


@dataclass(slots=True)
class QueryTrace:
    """The list of queries a command ran."""

    queries: list[TracedQuery] = field(default_factory=list)

    def add(self, query: TracedQuery) -> None:
        """Record one query."""
        self.queries.append(query)
