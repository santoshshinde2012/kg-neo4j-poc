"""Ports: the narrow interfaces the core depends on.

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
from kg_poc.domain.extraction import SettingsTable, TableFragment
from kg_poc.domain.health import HealthItem
from kg_poc.domain.model import Entity, EntityKind, GraphBatch, Manual, Page, Passage, UseInstruction
from kg_poc.domain.questions import RoutedQuestion
from kg_poc.domain.release import CheckResult, ReleaseEvent, ReleaseManifest, ReleaseRecord, ReleaseStatus

# ---------------------------------------------------------------- ingestion


class DocumentReader(Protocol):
    """Turns one file into pages of text. One reader per format family; register a new one to add a format."""

    @property
    def name(self) -> str: ...

    @property
    def suffixes(self) -> frozenset[str]: ...

    def read(self, path: Path) -> list[Page]: ...


class TableExtractor(Protocol):
    """Finds cooking-guide table fragments on pages.

    The deterministic default stands in for a schema-guided model task.
    """

    def extract(self, doc: Manual, pages: Sequence[Page]) -> list[TableFragment]: ...


class TableConsolidator(Protocol):
    def consolidate(self, fragments: Sequence[TableFragment]) -> tuple[list[SettingsTable], list[str]]: ...


class PassageBuilder(Protocol):
    def build(self, doc: Manual, pages: Sequence[Page], tables: Sequence[SettingsTable]) -> list[Passage]: ...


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

    def appliance_name(self, release_id: str, appliance_id: str) -> str | None: ...


class GuidanceQuery(Protocol):
    """The narrow serving tool: fixed relationship types and direction, parameterized, release-pinned."""

    def find_guidance(
        self, release_id: str, food_id: str, mode_id: str, region: str | None
    ) -> list[UseInstruction]: ...

    def manuals_for_appliance(self, release_id: str, appliance_id: str) -> list[Manual]: ...


@dataclass(frozen=True, slots=True)
class GraphIntegrity:
    instructions: int
    incomplete_instructions: int  # missing one of FOR_APPLIANCE, FOR_FOOD, IN_MODE, STATED_IN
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


class ReleaseRecorder(Protocol):
    """What building a candidate needs from the registry: a new id, a record, and a status."""

    def next_release_id(self) -> str: ...

    def register(self, manifest: ReleaseManifest) -> None: ...

    def set_status(self, release_id: str, status: ReleaseStatus, detail: str = "") -> None: ...


class ReleasePointer(Protocol):
    """What switching and rolling back need from the registry: read a record and move the active pointer."""

    def get(self, release_id: str) -> ReleaseRecord | None: ...

    def activate(self, release_id: str) -> str | None:
        """Atomically point readers at ``release_id``. Returns the previously active release id."""
        ...

    def previous(self) -> str | None:
        """The release that was active before the current one (the rollback target)."""
        ...


class ReleaseRegistry(ReleaseRecorder, ReleasePointer, Protocol):
    """The whole registry: the two narrower roles above, plus schema, listing and history."""

    def ensure_schema(self) -> None: ...

    def active(self) -> ReleaseRecord | None: ...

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
    """The read-only slice of the registry the answerer needs."""

    def active(self) -> ReleaseRecord | None: ...

    def get(self, release_id: str) -> ReleaseRecord | None: ...


class AssertionEvidence(Protocol):
    """Finds and checks the passage behind one assertion."""

    def join(self, release_id: str, u: UseInstruction) -> tuple[SupportResult, Passage | None]: ...


class Resettable(Protocol):
    """Removes every artifact this adapter owns. Used by demo and tests on the dedicated POC database only."""

    def reset_all(self) -> None: ...


class HealthProbe(Protocol):
    """Reports whether the stores are reachable, the schema is in place and a release is active (readiness)."""

    def check(self) -> list[HealthItem]: ...
