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
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    @property
    def prompt_version(self) -> str:
        """Changes whenever the instructions change, so cached answers from older instructions are not reused."""
        ...

    def extract(self, text: str, context: str) -> ExtractionResult:
        """Extract entities and relations from text."""


class ExtractionCache(Protocol):
    """Port for the extraction cache."""

    def get(self, key: str) -> ExtractionResult | None:
        """Return the cached result for the key, or None."""

    def put(self, key: str, result: ExtractionResult) -> None:
        """Store the result under the key."""


class Verdict(Protocol):
    """Port for the verdict."""

    @property
    def answer(self) -> str:
        """same, different or unsure."""
        ...

    @property
    def reason(self) -> str:
        """Return why the verdict was reached."""


class PairJudge(Protocol):
    """Port for the pair judge."""

    def judge(self, a: Entity, b: Entity, candidate: Candidate) -> Verdict:
        """Judge whether two candidate entities are the same."""


class ResolutionLayer(Protocol):
    """Port for the resolution layer."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    def apply(self, state: ResolutionState) -> None:
        """Apply this resolution layer to the shared state."""


class EntityResolver(Protocol):
    """Port for the entity resolver."""

    def resolve(
        self, mentions: Sequence[Mention], decisions: Sequence[Decision]
    ) -> tuple[list[Entity], list[SameAs], list[ReviewPair]]:
        """Resolve mentions into entities, merge links and review items."""


class ReferenceLinker(Protocol):
    """Port for the reference linker."""

    def link(
        self, chunks: Sequence[Chunk], sections: Sequence[Section], documents: Sequence[DocumentRecord]
    ) -> tuple[list[RefLink], list[str]]:
        """Links found, and a note for every reference that points at nothing."""
        ...


class GraphWriter(Protocol):
    """Port for the graph writer."""

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def write(self, build: GraphBuild) -> None:
        """Publish a graph build. Writing again replaces the previous graph; nothing is duplicated."""
        ...

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""


class GraphReader(Protocol):
    """Port for the graph reader."""

    def load(self) -> GraphBuild:
        """Load the stored data back into memory."""

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""

    def find(self, text: str) -> list[Entity]:
        """Entities whose name or any alias matches the text."""
        ...


class GraphIntegrity(Protocol):
    """Port for the graph integrity."""

    def problems(self) -> list[str]:
        """Integrity problems. A chunk without a page or a section, a section without a document, and so on."""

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
