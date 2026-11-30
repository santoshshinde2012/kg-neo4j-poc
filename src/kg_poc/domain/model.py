"""Entities, evidence identity and the scoped use-instruction assertion.

Everything here is an immutable value object. The use instruction is a record in its own right (the hybrid design
article, "The ontology is a contract"): appliance, food, mode, temperature, unit, accessory, cook time and footnotes
stay together with one source location, instead of being flattened into independent appliance-to-food and
appliance-to-mode edges.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum


class EntityKind(StrEnum):
    """The entity kind values."""

    APPLIANCE = "Appliance"
    FEATURE = "Feature"
    FOOD = "Food"
    MODE = "Mode"


@dataclass(frozen=True, slots=True)
class Entity:
    """A governed entity. ``id`` is the governed identity; names and aliases are never used as keys."""

    kind: EntityKind
    id: str
    name: str
    aliases: tuple[str, ...] = ()

    def all_names(self) -> tuple[str, ...]:
        """Return the name and every alias."""
        return (self.name, *self.aliases)


@dataclass(frozen=True, slots=True)
class Appliance:
    """An appliance and the manuals that describe it."""

    id: str
    name: str
    category: str
    region: str
    feature_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Manual:
    """One version of one manual file, identified by content hash as well as by its declared version."""

    doc_id: str
    version: str
    appliance_id: str
    region: str
    sha256: str
    source_path: str
    media_type: str
    supersedes_version: str | None = None

    @property
    def version_id(self) -> str:
        """Return the id of this version of the manual."""
        return f"{self.doc_id}@{self.version}"


@dataclass(frozen=True, slots=True)
class EvidenceRef:
    """Where a fact or passage came from. Two refs are the same evidence only if every field matches."""

    doc_version_id: str
    sha256: str
    page: int
    section: str
    row: int | None = None

    def short(self) -> str:
        """Return a short label for the evidence."""
        row = f", row {self.row}" if self.row is not None else ""
        return f"{self.doc_version_id} p.{self.page} ({self.section}{row})"


@dataclass(frozen=True, slots=True)
class Qualifier:
    """A footnote or condition that qualifies an instruction. ``text`` is None when the marker lost its text."""

    marker: str
    text: str | None

    @property
    def resolved(self) -> bool:
        """Return whether the qualifier is a known entity."""
        return bool(self.text)


@dataclass(frozen=True, slots=True)
class Passage:
    """A retrievable unit of manual text with its evidence identity."""

    passage_id: str
    text: str
    evidence: EvidenceRef
    kind: str = "section"


@dataclass(frozen=True, slots=True)
class Page:
    """One page of text from a manual."""

    number: int
    text: str
    reader: str


@dataclass(frozen=True, slots=True)
class UseInstruction:
    """A scoped, source-backed cooking instruction (the intermediary node in the graph)."""

    assertion_id: str
    appliance_id: str
    food_id: str
    mode_id: str
    region: str
    temperature_text: str
    temperature_value: float
    unit: str
    accessory: str
    cook_time: str
    qualifiers: tuple[Qualifier, ...]
    evidence: EvidenceRef
    passage_id: str
    food_mention: str
    mode_mention: str
    extraction_run: str

    @staticmethod
    def make_id(evidence: EvidenceRef, appliance_id: str, food_id: str, mode_id: str, accessory: str) -> str:
        """Stable identity derived from source location and scope, so a re-run does not duplicate assertions."""
        raw = "|".join(
            [
                evidence.doc_version_id,
                evidence.sha256,
                str(evidence.page),
                str(evidence.row),
                appliance_id,
                food_id,
                mode_id,
                accessory.lower(),
            ]
        )
        return "UI-" + hashlib.sha256(raw.encode()).hexdigest()[:16]


@dataclass(frozen=True, slots=True)
class HeldInstruction:
    """An extracted row that did not pass the contract. It is reported, never published to the graph."""

    reasons: tuple[str, ...]
    evidence: EvidenceRef
    summary: str


@dataclass(frozen=True, slots=True)
class UnsupportedInput:
    """A file no registered reader can handle. Reported for review; never counted as extracted."""

    doc_version_id: str
    path: str
    reason: str


@dataclass(frozen=True, slots=True)
class GraphBatch:
    """Everything one build publishes to the graph store for one release."""

    entities: tuple[Entity, ...] = ()
    appliances: tuple[Appliance, ...] = ()
    documents: tuple[Manual, ...] = ()
    instructions: tuple[UseInstruction, ...] = ()


@dataclass(frozen=True, slots=True)
class IngestReport:
    """What happened to every input, so a gap is visible instead of being counted as extracted."""

    documents_read: tuple[str, ...] = ()
    unsupported: tuple[UnsupportedInput, ...] = ()
    held_for_review: tuple[HeldInstruction, ...] = ()
    warnings: tuple[str, ...] = ()
    readers_used: dict[str, str] = field(default_factory=dict)
