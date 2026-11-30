"""Structured answers. Every status other than ANSWERED says what is missing instead of guessing."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from kg_poc.domain.model import EvidenceRef, UseInstruction


class AnswerStatus(StrEnum):
    """The answer status values."""

    ANSWERED = "answered"
    NEEDS_CONTEXT = "needs_context"
    AMBIGUOUS_NAME = "ambiguous_name"
    UNKNOWN_NAME = "unknown_name"
    NO_EXTRACTED_ASSERTION = "no_extracted_assertion"
    WITHHELD = "withheld"
    EVIDENCE_UNAVAILABLE = "evidence_unavailable"
    UNSUPPORTED_QUESTION = "unsupported_question"


@dataclass(frozen=True, slots=True)
class Citation:
    """A pointer to the passage and manual behind a finding."""

    passage_id: str
    evidence: EvidenceRef
    quote: str


@dataclass(frozen=True, slots=True)
class SupportResult:
    """Outcome of the assertion-to-passage support check, with one reason per failed check."""

    supported: bool
    passage_id: str | None
    failures: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Finding:
    """One graph assertion joined to the passage that supports (or fails to support) it."""

    instruction: UseInstruction
    appliance_name: str
    support: SupportResult
    citation: Citation | None


@dataclass(frozen=True, slots=True)
class Answer:
    """A finished answer with its status, findings, citations and notes."""

    question: str
    status: AnswerStatus
    release_id: str | None
    findings: tuple[Finding, ...] = ()
    withheld: tuple[Finding, ...] = ()
    citations: tuple[Citation, ...] = ()
    missing_context: tuple[str, ...] = ()
    candidates: dict[str, tuple[str, ...]] = field(default_factory=dict)
    notes: tuple[str, ...] = ()
    unchecked_sources: tuple[str, ...] = ()
    temperature_requested: bool = False
