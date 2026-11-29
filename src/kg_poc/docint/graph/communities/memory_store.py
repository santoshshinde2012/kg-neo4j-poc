"""In-memory storage for communities and their reports (tests and the offline demo)."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.graph.communities.model import Community


class InMemoryCommunityStore:
    def __init__(self) -> None:
        self._communities: list[Community] = []

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def replace(self, communities: Sequence[Community]) -> None:
        self._communities = list(communities)

    def load(self) -> list[Community]:
        return list(self._communities)

    def reset_all(self) -> None:
        self._communities = []
