"""The words of the answer: a rung on the ladder, a cause when there is no answer, and evidence with its source."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from kg_poc.docint.model import Box


class Rung(StrEnum):
    ANSWER = "answer"
    WARNING = "answer with a warning"
    PARTIAL = "partial answer"
    DECLINE = "could not answer"


class Cause(StrEnum):
    NOT_IN_DOCUMENTS = "the information is not in the documents"
    SEARCH_MISSED = "it may be there but search did not find it"
    DOCUMENTS_DISAGREE = "the documents disagree"
    UNCLEAR = "the question is unclear"
    NOT_ALLOWED = "the information is not available to this person"  # shown with the same reply as not found


PATHS = ("simple_fact", "linked", "counting", "big_picture", "sheet")


@dataclass(frozen=True, slots=True)
class Route:
    path: str
    reason: str


@dataclass(frozen=True, slots=True)
class AskContext:
    as_of: str | None = None


@dataclass(frozen=True, slots=True)
class EvidenceItem:
    """One piece of evidence with where it came from. The id is what a claim cites."""

    kind: str  # chunk, fact, reference, table, count, community
    text: str
    doc_id: str = ""
    doc_title: str = ""
    version: str = ""
    valid_from: str | None = None
    valid_to: str | None = None
    page: int = 0
    section: str = ""
    box: Box | None = None
    chunk_id: str = ""
    score: float = 0.0
    quality: float | None = None  # below 1 for text read from a picture
    low_confidence: bool = False
    doc_key: str = ""
    id: str = ""


@dataclass(frozen=True, slots=True)
class Evidence:
    items: tuple[EvidenceItem, ...] = ()
    notes: tuple[str, ...] = ()  # for example "the graph walk stopped at 25 links"
    searched: tuple[str, ...] = ()  # what was looked at, so a decline can say it
    weights: Mapping[str, float] = field(default_factory=dict)  # how much each question word tells apart

    def __bool__(self) -> bool:
        return bool(self.items)


@dataclass(frozen=True, slots=True)
class Claim:
    text: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DocAnswer:
    question: str
    rung: Rung
    text: str
    claims: tuple[Claim, ...] = ()
    evidence: tuple[EvidenceItem, ...] = ()
    route: Route = Route("simple_fact", "")
    warnings: tuple[str, ...] = ()
    cause: Cause | None = None
    related: tuple[EvidenceItem, ...] = ()  # shown as related, never as the answer
    choices: tuple[str, ...] = ()  # the short question back, with two or three ways to answer it
    searched: tuple[str, ...] = ()
    next_step: str = ""
    general_knowledge: bool = False
    answer_id: str = ""
    elapsed_ms: float = 0.0
    unsupported: int = 0  # claims the checker removed
    notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class Conflict:
    """Two versions of one document that say different things about the question."""

    doc_key: str
    newest: EvidenceItem
    older: tuple[EvidenceItem, ...]


@dataclass(frozen=True, slots=True)
class Review:
    """Everything the policy looks at. It is built from checks, never from what the writer says about itself."""

    question: str
    route: Route
    evidence: Evidence
    claims: tuple[Claim, ...]
    removed: tuple[Claim, ...] = ()
    conflicts: tuple[Conflict, ...] = ()
    choices: tuple[str, ...] = ()
    ctx: AskContext = AskContext()
    retried: bool = False
    general: str | None = None
