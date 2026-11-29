"""The ports the community service depends on: a store for communities and a report writer."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from kg_poc.docint.graph.communities.model import Community
from kg_poc.docint.graph.model import GraphBuild


class CommunityDetector(Protocol):
    def detect(self, edges: Mapping[tuple[str, str], float]) -> list[set[str]]:
        """Groups of node ids from weighted undirected edges. Every node appears in exactly one group."""
        ...


class CommunitySummarizer(Protocol):
    def summarize(self, members: Sequence[str], build: GraphBuild, doc_titles: Mapping[str, str]) -> tuple[str, str]:
        """(title, report) for one group of entity ids."""
        ...


class CommunityStore(Protocol):
    def ensure_schema(self) -> None: ...

    def replace(self, communities: Sequence[Community]) -> None:
        """Store these communities and no others, with a link from each member entity."""
        ...

    def load(self) -> list[Community]: ...

    def reset_all(self) -> None: ...
