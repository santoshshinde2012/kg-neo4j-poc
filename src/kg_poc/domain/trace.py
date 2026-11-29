"""A record of the database queries one command ran, so a reader can see exactly what Neo4j was asked."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class TracedQuery:
    statement: str
    parameters: dict[str, Any]
    rows: tuple[dict[str, Any], ...]


@dataclass(slots=True)
class QueryTrace:
    queries: list[TracedQuery] = field(default_factory=list)

    def add(self, query: TracedQuery) -> None:
        self.queries.append(query)
