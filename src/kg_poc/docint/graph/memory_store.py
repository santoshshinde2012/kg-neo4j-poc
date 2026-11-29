"""In-memory entity graph store. Same contract as the Neo4j store."""

from __future__ import annotations

from kg_poc.docint.graph.model import Entity, GraphBuild
from kg_poc.docint.graph.resolution.names import clean_name


class InMemoryEntityStore:
    def __init__(self) -> None:
        self._build = GraphBuild(run_id="")

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def write(self, build: GraphBuild) -> None:
        self._build = build

    def load(self) -> GraphBuild:
        return self._build

    def counts(self) -> dict[str, int]:
        return self._build.counts()

    def find(self, text: str) -> list[Entity]:
        wanted = clean_name(text)
        if not wanted:
            return []
        return [e for e in self._build.entities if any(wanted in clean_name(n) for n in (e.name, *e.aliases))]

    def reset_all(self) -> None:
        self._build = GraphBuild(run_id="")
