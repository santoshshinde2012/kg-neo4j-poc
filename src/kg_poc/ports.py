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
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    @property
    def suffixes(self) -> frozenset[str]:
        """Return the file suffixes this reader handles."""

    def read(self, path: Path) -> list[Page]:
        """Read the file into pages."""


class TableExtractor(Protocol):
    """Finds cooking-guide table fragments on pages.

    The deterministic default stands in for a schema-guided model task.
    """

    def extract(self, doc: Manual, pages: Sequence[Page]) -> list[TableFragment]:
        """Extract table fragments from the pages."""


class TableConsolidator(Protocol):
    """Port for the table consolidator."""

    def consolidate(self, fragments: Sequence[TableFragment]) -> tuple[list[SettingsTable], list[str]]:
        """Merge table fragments into complete settings tables."""


class PassageBuilder(Protocol):
    """Port for the passage builder."""

    def build(self, doc: Manual, pages: Sequence[Page], tables: Sequence[SettingsTable]) -> list[Passage]:
        """Build the searchable passages for a document."""


class EntityResolver(Protocol):
    """Proposes governed identities for a mention. Returns every candidate; the caller decides what ambiguity means."""

    def candidates(self, kind: EntityKind, mention: str) -> tuple[str, ...]:
        """Return the ids this mention could refer to."""


# ---------------------------------------------------------------- graph store


class GraphWriter(Protocol):
    """Port for the graph writer."""

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def write(self, release_id: str, batch: GraphBatch) -> None:
        """Write one release's nodes and relationships into the graph."""

    def delete_release(self, release_id: str) -> None:
        """Delete everything stored for one release."""


class EntityLookup(Protocol):
    """Port for the entity lookup."""

    def has_release(self, release_id: str) -> bool:
        """Return whether anything is stored for the release."""

    def find_entities(self, release_id: str, kind: EntityKind, name: str) -> list[Entity]:
        """Find entities of one kind whose name matches the text."""

    def appliance_name(self, release_id: str, appliance_id: str) -> str | None:
        """Return the display name of an appliance, or None when it is unknown."""


class GuidanceQuery(Protocol):
    """The narrow serving tool: fixed relationship types and direction, parameterized, release-pinned."""

    def find_guidance(self, release_id: str, food_id: str, mode_id: str, region: str | None) -> list[UseInstruction]:
        """Find the checked instructions for a food in a mode, filtered by region."""

    def manuals_for_appliance(self, release_id: str, appliance_id: str) -> list[Manual]:
        """Return the manuals that document an appliance."""


@dataclass(frozen=True, slots=True)
class GraphIntegrity:
    """Counts of nodes and relationships plus the broken links found."""

    instructions: int
    incomplete_instructions: int  # missing one of FOR_APPLIANCE, FOR_FOOD, IN_MODE, STATED_IN
    entities: int
    documents: int
    relationship_types: tuple[str, ...]


class GraphInspector(Protocol):
    """Port for the graph inspector."""

    def integrity(self, release_id: str) -> GraphIntegrity:
        """Count the nodes and relationships of a release and list any broken links."""

    def instructions(self, release_id: str) -> list[UseInstruction]:
        """Return every use instruction stored for the release."""


# ---------------------------------------------------------------- passage store


@dataclass(frozen=True, slots=True)
class ScoredPassage:
    """A passage with its search score."""

    passage: Passage
    score: float


class PassageWriter(Protocol):
    """Port for the passage writer."""

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def write(self, release_id: str, passages: Sequence[Passage]) -> None:
        """Store the passages for one release."""

    def delete_release(self, release_id: str) -> None:
        """Delete everything stored for one release."""


class PassageRetriever(Protocol):
    """Port for the passage retriever."""

    def has_release(self, release_id: str) -> bool:
        """Return whether anything is stored for the release."""

    def search(
        self, release_id: str, query: str, doc_version_ids: Sequence[str] | None, limit: int
    ) -> list[ScoredPassage]:
        """Return the best matching passages of a release for the query."""


@runtime_checkable
class Embedder(Protocol):
    """Any embedding model. The local default is a deterministic hashing embedder (no network, no keys)."""

    @property
    def dimensions(self) -> int:
        """Return the length of the embedding vectors."""

    def embed(self, text: str) -> tuple[float, ...]:
        """Turn the text into an embedding vector."""


class PassageScorer(Protocol):
    """Port for the passage scorer."""

    def score(self, query: str, passages: Sequence[Passage]) -> list[ScoredPassage]:
        """Score the passages against the query, best first."""


# ---------------------------------------------------------------- answering


class QuestionRouter(Protocol):
    """Port for the question router."""

    def route(self, text: str) -> RoutedQuestion:
        """Classify the question and pull out the names and options in it."""


class SupportChecker(Protocol):
    """Port for the support checker."""

    def check(self, instruction: UseInstruction, passage: Passage | None) -> SupportResult:
        """Check whether the passage supports the instruction."""


class AnswerComposer(Protocol):
    """Renders a structured answer. A language model could replace the template, but never the evidence checks."""

    def render(self, answer: Answer) -> str:
        """Turn an answer into the text shown to the user."""


# ---------------------------------------------------------------- releases


class ReleaseRecorder(Protocol):
    """What building a candidate needs from the registry: a new id, a record, and a status."""

    def next_release_id(self) -> str:
        """Return the next unused release id."""

    def register(self, manifest: ReleaseManifest) -> None:
        """Record a new release and its manifest."""

    def set_status(self, release_id: str, status: ReleaseStatus, detail: str = "") -> None:
        """Change a release's status and record why."""


class ReleasePointer(Protocol):
    """What switching and rolling back need from the registry: read a record and move the active pointer."""

    def get(self, release_id: str) -> ReleaseRecord | None:
        """Return one release record, or None when the id is unknown."""

    def activate(self, release_id: str) -> str | None:
        """Atomically point readers at ``release_id``. Returns the previously active release id."""
        ...

    def previous(self) -> str | None:
        """The release that was active before the current one (the rollback target)."""
        ...


class ReleaseRegistry(ReleaseRecorder, ReleasePointer, Protocol):
    """The whole registry: the two narrower roles above, plus schema, listing and history."""

    def ensure_schema(self) -> None:
        """Nothing to create in memory."""

    def active(self) -> ReleaseRecord | None:
        """Return the active release, or None when none is active."""

    def list_releases(self) -> list[ReleaseRecord]:
        """Return every release record."""

    def history(self) -> list[ReleaseEvent]:
        """Return the release events, oldest first."""


class Clock(Protocol):
    """Port for the clock."""

    def now_iso(self) -> str:
        """Return the current time as an ISO 8601 string."""


class ReleaseCheck(Protocol):
    """One validation gate run against a candidate release before readers can see it."""

    @property
    def name(self) -> str:
        """Saved on every chunk it embeds, so a change of model is visible and old vectors are not mixed in."""

    def run(self, release_id: str) -> CheckResult:
        """Run this gate against the release and return its result."""


class ReleaseReader(Protocol):
    """The read-only slice of the registry the answerer needs."""

    def active(self) -> ReleaseRecord | None:
        """Return the active release, or None when none is active."""

    def get(self, release_id: str) -> ReleaseRecord | None:
        """Return one release record, or None when the id is unknown."""


class AssertionEvidence(Protocol):
    """Finds and checks the passage behind one assertion."""

    def join(self, release_id: str, u: UseInstruction) -> tuple[SupportResult, Passage | None]:
        """Retrieve inside the assertion's own manual version and release, then check the passage supports it."""


class Resettable(Protocol):
    """Removes every artifact this adapter owns. Used by demo and tests on the dedicated POC database only."""

    def reset_all(self) -> None:
        """Delete everything this store holds, so the next run starts clean."""


class HealthProbe(Protocol):
    """Reports whether the stores are reachable, the schema is in place and a release is active (readiness)."""

    def check(self) -> list[HealthItem]:
        """Run the checks and return one item per result."""
