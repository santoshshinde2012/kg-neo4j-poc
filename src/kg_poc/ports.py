"""Ports: the narrow interfaces the core depends on (dependency inversion).

Each Protocol has one reason to change. Core services receive implementations through the composition root and
never import an adapter. Neo4j, file and in-memory adapters all satisfy the same contracts, and the shared contract
tests in ``tests/`` run against more than one implementation to keep them substitutable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from kg_poc.domain.answers import Answer, SupportResult
from kg_poc.domain.extraction import TableFragment, UseRateTable
from kg_poc.domain.model import Entity, EntityKind, GraphBatch, LabelDocument, Page, Passage, UseInstruction
from kg_poc.domain.questions import RoutedQuestion
from kg_poc.domain.release import CheckResult, ReleaseEvent, ReleaseManifest, ReleaseRecord, ReleaseStatus

# ---------------------------------------------------------------- ingestion


class DocumentReader(Protocol):
    """Turns one file into pages of text. One reader per format family (open/closed: register a new one)."""

    @property
    def name(self) -> str: ...

    @property
    def suffixes(self) -> frozenset[str]: ...

    def read(self, path: Path) -> list[Page]: ...


class TableExtractor(Protocol):
    """Finds use-rate table fragments on pages. The deterministic default stands in for a schema-guided model task."""

    def extract(self, doc: LabelDocument, pages: Sequence[Page]) -> list[TableFragment]: ...


class TableConsolidator(Protocol):
    def consolidate(self, fragments: Sequence[TableFragment]) -> tuple[list[UseRateTable], list[str]]: ...


class PassageBuilder(Protocol):
    def build(self, doc: LabelDocument, pages: Sequence[Page], tables: Sequence[UseRateTable]) -> list[Passage]: ...


class EntityResolver(Protocol):
    """Proposes governed identities for a mention. Returns every candidate; the caller decides what ambiguity means."""

    def candidates(self, kind: EntityKind, mention: str) -> tuple[str, ...]: ...


# ---------------------------------------------------------------- graph store


class GraphWriter(Protocol):
    def ensure_schema(self) -> None: ...

    def write(self, release_id: str, batch: GraphBatch) -> None: ...

    def delete_release(self, release_id: str) -> None: ...


class EntityLookup(Protocol):
    def has_release(self, release_id: str) -> bool: ...

    def find_entities(self, release_id: str, kind: EntityKind, name: str) -> list[Entity]: ...

    def product_name(self, release_id: str, product_id: str) -> str | None: ...


class GuidanceQuery(Protocol):
    """The narrow serving tool: fixed relationship types and direction, parameterized, release-pinned."""

    def find_guidance(
        self, release_id: str, crop_id: str, pest_id: str, market: str | None
    ) -> list[UseInstruction]: ...

    def labels_for_product(self, release_id: str, product_id: str) -> list[LabelDocument]: ...


@dataclass(frozen=True, slots=True)
class GraphIntegrity:
    instructions: int
    incomplete_instructions: int  # missing one of FOR_PRODUCT, ON_CROP, TARGETS, STATED_IN
    entities: int
    documents: int
    relationship_types: tuple[str, ...]


class GraphInspector(Protocol):
    def integrity(self, release_id: str) -> GraphIntegrity: ...

    def instructions(self, release_id: str) -> list[UseInstruction]: ...


# ---------------------------------------------------------------- passage store


@dataclass(frozen=True, slots=True)
class ScoredPassage:
    passage: Passage
    score: float


class PassageWriter(Protocol):
    def ensure_schema(self) -> None: ...

    def write(self, release_id: str, passages: Sequence[Passage]) -> None: ...

    def delete_release(self, release_id: str) -> None: ...


class PassageRetriever(Protocol):
    def has_release(self, release_id: str) -> bool: ...

    def search(
        self, release_id: str, query: str, doc_version_ids: Sequence[str] | None, limit: int
    ) -> list[ScoredPassage]: ...


@runtime_checkable
class Embedder(Protocol):
    """Any embedding model. The local default is a deterministic hashing embedder (no network, no keys)."""

    @property
    def dimensions(self) -> int: ...

    def embed(self, text: str) -> tuple[float, ...]: ...


class PassageScorer(Protocol):
    def score(self, query: str, passages: Sequence[Passage]) -> list[ScoredPassage]: ...


# ---------------------------------------------------------------- answering


class QuestionRouter(Protocol):
    def route(self, text: str) -> RoutedQuestion: ...


class SupportChecker(Protocol):
    def check(self, instruction: UseInstruction, passage: Passage | None) -> SupportResult: ...


class AnswerComposer(Protocol):
    """Renders a structured answer. A language model could replace the template, but never the evidence checks."""

    def render(self, answer: Answer) -> str: ...


# ---------------------------------------------------------------- releases


class ReleaseRegistry(Protocol):
    def ensure_schema(self) -> None: ...

    def next_release_id(self) -> str: ...

    def register(self, manifest: ReleaseManifest) -> None: ...

    def set_status(self, release_id: str, status: ReleaseStatus, detail: str = "") -> None: ...

    def activate(self, release_id: str) -> str | None:
        """Atomically point readers at ``release_id``. Returns the previously active release id."""
        ...

    def active(self) -> ReleaseRecord | None: ...

    def previous(self) -> str | None:
        """The release that was active before the current one (the rollback target)."""
        ...

    def get(self, release_id: str) -> ReleaseRecord | None: ...

    def list_releases(self) -> list[ReleaseRecord]: ...

    def history(self) -> list[ReleaseEvent]: ...


class Clock(Protocol):
    def now_iso(self) -> str: ...


class ReleaseCheck(Protocol):
    """One validation gate run against a candidate release before readers can see it."""

    @property
    def name(self) -> str: ...

    def run(self, release_id: str) -> CheckResult: ...


class ReleaseReader(Protocol):
    """The read-only slice of the registry the answerer needs (interface segregation)."""

    def active(self) -> ReleaseRecord | None: ...

    def get(self, release_id: str) -> ReleaseRecord | None: ...


class AssertionEvidence(Protocol):
    """Finds and checks the passage behind one assertion."""

    def join(self, release_id: str, u: UseInstruction) -> tuple[SupportResult, Passage | None]: ...


class Resettable(Protocol):
    """Removes every artifact this adapter owns. Used by demo and tests on the dedicated POC database only."""

    def reset_all(self) -> None: ...
