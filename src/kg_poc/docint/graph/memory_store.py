"""In-memory entity graph store. Same contract as the Neo4j store."""

from __future__ import annotations

from kg_poc.docint.graph.model import Entity, GraphBuild
from kg_poc.docint.graph.resolution.names import clean_name


class InMemoryEntityStore:
    """In-memory entity store, for tests and the offline demo."""

    def __init__(self) -> None:
        """Create the in-memory entity store."""
        self._build = GraphBuild(run_id="")

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def write(self, build: GraphBuild) -> None:
        """Store everything in the build, replacing any earlier copy of the same documents."""
        self._build = build

    def load(self) -> GraphBuild:
        """Load the stored data back into memory."""
        return self._build

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""
        return self._build.counts()

    def find(self, text: str) -> list[Entity]:
        """Entities whose name or any alias matches the text."""
        wanted = clean_name(text)
        if not wanted:
            return []
        return [e for e in self._build.entities if any(wanted in clean_name(n) for n in (e.name, *e.aliases))]

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._build = GraphBuild(run_id="")
