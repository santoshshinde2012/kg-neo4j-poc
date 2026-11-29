"""Ports of the entity graph. Each is small; an implementation only has to know its own job."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

from kg_poc.docint.graph.model import (
    Decision,
    Entity,
    ExtractionResult,
    Fact,
    GraphBuild,
    IdPair,
    Mention,
    RefLink,
    ReviewPair,
    SameAs,
)
from kg_poc.docint.model import Chunk, DocumentRecord, Section

if TYPE_CHECKING:
    from kg_poc.docint.graph.resolution.state import Candidate, ResolutionState


class Extractor(Protocol):
    """Reads one chunk and proposes entities and relations. The checker decides what survives."""

    @property
    def name(self) -> str: ...

    @property
    def prompt_version(self) -> str:
        """Changes whenever the instructions change, so cached answers from older instructions are not reused."""
        ...

    def extract(self, text: str, context: str) -> ExtractionResult: ...


class ExtractionCache(Protocol):
    def get(self, key: str) -> ExtractionResult | None: ...

    def put(self, key: str, result: ExtractionResult) -> None: ...


class Verdict(Protocol):
    @property
    def answer(self) -> str:
        """same, different or unsure."""
        ...

    @property
    def reason(self) -> str: ...


class PairJudge(Protocol):
    def judge(self, a: Entity, b: Entity, candidate: Candidate) -> Verdict: ...


class ResolutionLayer(Protocol):
    @property
    def name(self) -> str: ...

    def apply(self, state: ResolutionState) -> None: ...


class EntityResolver(Protocol):
    def resolve(
        self, mentions: Sequence[Mention], decisions: Sequence[Decision]
    ) -> tuple[list[Entity], list[SameAs], list[ReviewPair]]: ...


class ReferenceLinker(Protocol):
    def link(
        self, chunks: Sequence[Chunk], sections: Sequence[Section], documents: Sequence[DocumentRecord]
    ) -> tuple[list[RefLink], list[str]]:
        """Links found, and a note for every reference that points at nothing."""
        ...


class GraphWriter(Protocol):
    def ensure_schema(self) -> None: ...

    def write(self, build: GraphBuild) -> None:
        """Publish a graph build. Writing again replaces the previous graph; nothing is duplicated."""
        ...

    def reset_all(self) -> None: ...


class GraphReader(Protocol):
    def load(self) -> GraphBuild: ...

    def counts(self) -> dict[str, int]: ...

    def find(self, text: str) -> list[Entity]:
        """Entities whose name or any alias matches the text."""
        ...


class GraphIntegrity(Protocol):
    def problems(self) -> list[str]: ...

    def prune(self) -> int:
        """Remove mentions, entities and facts whose evidence chunk no longer exists. Returns how many were removed."""
        ...


__all__ = [
    "Decision",
    "Entity",
    "ExtractionCache",
    "ExtractionResult",
    "Extractor",
    "Fact",
    "GraphBuild",
    "GraphIntegrity",
    "GraphReader",
    "GraphWriter",
    "IdPair",
    "PairJudge",
    "ReferenceLinker",
    "ResolutionLayer",
]
