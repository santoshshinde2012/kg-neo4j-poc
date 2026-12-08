"""Records of the entity graph. Mentions are what an extractor saw; entities are what resolution decides they are."""

from __future__ import annotations

from dataclasses import dataclass, field

IdPair = tuple[str, str]  # (kind, value) such as ("tax_id", "GB123456789")


class ExtractionError(Exception):
    """An extractor could not read a chunk. The chunk is skipped and the reason is kept; nothing is cached."""


@dataclass(frozen=True, slots=True)
class ExtractedEntity:
    """An entity as the extractor first found it."""

    name: str
    label: str
    confidence: float
    sentence: str
    ids: tuple[IdPair, ...] = ()


@dataclass(frozen=True, slots=True)
class ExtractedRelation:
    """A relation as the extractor first found it."""

    source: str
    source_label: str
    type: str
    target: str
    target_label: str
    confidence: float
    sentence: str
    related_kind: str = ""  # the type property when type is RELATED_TO


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """The entities and relations found in one chunk."""

    entities: tuple[ExtractedEntity, ...] = ()
    relations: tuple[ExtractedRelation, ...] = ()


@dataclass(frozen=True, slots=True)
class Dropped:
    """Something the checker removed, with the reason, so a prompt change can be judged on what it lost."""

    what: str
    reason: str
    chunk_id: str = ""


@dataclass(frozen=True, slots=True)
class Mention:
    """One place where an entity was seen, with its chunk and confidence."""

    id: str
    chunk_id: str
    doc_id: str
    name: str
    label: str
    confidence: float
    sentence: str
    run_id: str
    extractor: str
    low_confidence: bool = False
    ids: tuple[IdPair, ...] = ()
    entity_id: str = ""  # the entity this mention resolves to


@dataclass(frozen=True, slots=True)
class Entity:
    """A thing the documents talk about, after resolution."""

    id: str
    name: str
    label: str
    aliases: tuple[str, ...]
    confidence: float
    mention_count: int
    low_confidence: bool = False
    ids: tuple[IdPair, ...] = ()
    merged_into: str = ""  # the canonical entity when a SAME_AS link is active; the node itself stays


@dataclass(frozen=True, slots=True)
class SameAs:
    """A decision that two entities are one thing. Both entities stay; undoing it changes only this record."""

    id: str
    source_id: str  # the alias
    target_id: str  # the canonical entity
    layer: int  # 0 human decision, 2 strong id, 4 judge
    method: str
    confidence: float
    decided_by: str
    status: str = "active"  # active or undone


@dataclass(frozen=True, slots=True)
class ReviewPair:
    """Two entities that might be the same, waiting for a person."""

    id: str
    a_id: str
    b_id: str
    reason: str
    score: float
    status: str = "open"  # open or closed


@dataclass(frozen=True, slots=True)
class Decision:
    """A person's answer about a pair. It survives rebuilds, so the same question is not asked twice."""

    a_id: str
    b_id: str
    verdict: str  # same or different


@dataclass(frozen=True, slots=True)
class Fact:
    """A relation between two entities with the evidence it came from."""

    id: str
    source_id: str
    target_id: str
    type: str
    related_kind: str
    confidence: float
    sentence: str
    chunk_id: str
    doc_id: str
    run_id: str
    low_confidence: bool = False
    ontology_version: str = ""  # the ontology the fact was written under, such as docint/2


@dataclass(frozen=True, slots=True)
class RefLink:
    """A chunk that points at another part of the documents ("as per Policy 4.2", "see Annex B")."""

    chunk_id: str
    section_id: str
    text: str


@dataclass(frozen=True, slots=True)
class GraphBuild:
    """Everything one run of the entity graph produced."""

    run_id: str
    mentions: tuple[Mention, ...] = ()
    entities: tuple[Entity, ...] = ()
    same_as: tuple[SameAs, ...] = ()
    review: tuple[ReviewPair, ...] = ()
    decisions: tuple[Decision, ...] = ()
    facts: tuple[Fact, ...] = ()
    refs: tuple[RefLink, ...] = ()
    dropped: tuple[Dropped, ...] = ()
    unresolved: tuple[str, ...] = ()
    extractor: str = ""
    cache_hits: int = 0
    notes: tuple[str, ...] = field(default_factory=tuple)

    def counts(self) -> dict[str, int]:
        """Return the node and relationship counts by kind."""
        return {
            "Entity": len(self.entities),
            "Canonical": sum(not e.merged_into for e in self.entities),
            "Mention": len(self.mentions),
            "SAME_AS": sum(s.status == "active" for s in self.same_as),
            "Fact": len(self.facts),
            "REFERS_TO": len(self.refs),
            "Review": sum(r.status == "open" for r in self.review),
        }
