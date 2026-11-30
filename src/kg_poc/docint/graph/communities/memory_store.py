"""In-memory storage for communities and their reports (tests and the offline demo)."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.graph.communities.model import Community


class InMemoryCommunityStore:
    """In-memory community store, for tests and the offline demo."""

    def __init__(self) -> None:
        """Create the in-memory community store."""
        self._communities: list[Community] = []

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def replace(self, communities: Sequence[Community]) -> None:
        """Store these communities and no others, with a link from each member entity."""
        self._communities = list(communities)

    def load(self) -> list[Community]:
        """Load the stored data back into memory."""
        return list(self._communities)

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""
        self._communities = []
