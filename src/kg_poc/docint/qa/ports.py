"""Ports of question answering. Each is small, so a router, a handler, a writer or a policy can be replaced alone."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from kg_poc.docint.qa.model import AskContext, Claim, Conflict, DocAnswer, Evidence, Review, Route


class CypherError(Exception):
    """A query failed or ran past its limits. The message is safe to show and to hand back to the planner."""


class QuestionRouter(Protocol):
    def route(self, question: str) -> Route: ...


class PathHandler(Protocol):
    """Gathers evidence for one path. Register a handler for a path; the service does not change."""

    @property
    def path(self) -> str: ...

    def gather(self, question: str, ctx: AskContext) -> Evidence: ...


class QueryRewriter(Protocol):
    def rewrite(self, question: str) -> str: ...


class AnswerWriter(Protocol):
    """Turns evidence into claims, each citing evidence ids. A claim without an id is not allowed."""

    def write(self, question: str, evidence: Evidence) -> list[Claim]: ...


class AnswerPolicy(Protocol):
    """Decides, from checks outside the model, how far the system may commit."""

    def decide(self, review: Review) -> DocAnswer: ...


class ClaimChecking(Protocol):
    def check(self, claims: Sequence[Claim], evidence: Evidence) -> tuple[list[Claim], list[Claim]]:
        """(kept, removed). A claim stays only when the evidence it cites supports it."""
        ...


class ConflictFinding(Protocol):
    def find(self, evidence: Evidence) -> list[Conflict]: ...


class Ambiguity(Protocol):
    def choices(self, question: str, evidence: Evidence) -> tuple[str, ...]:
        """Two or three ways to read the question, or nothing when it is clear enough."""
        ...


class GeneralKnowledge(Protocol):
    def answer(self, question: str) -> str | None: ...


class AnswerObserver(Protocol):
    """Called once per answer. Audit and the gap log hook in here without the service knowing about them."""

    def observe(self, answer: DocAnswer) -> None: ...


class CypherPlan(Protocol):
    @property
    def text(self) -> str: ...

    @property
    def params(self) -> Mapping[str, Any]: ...

    @property
    def template(self) -> str: ...

    @property
    def describe(self) -> str:
        """What the rows are, in words, for the answer ("contracts that Acme Corp is party to")."""
        ...


class CypherPlanner(Protocol):
    def plan(self, question: str) -> CypherPlan | None: ...

    def revise(self, plan: CypherPlan, problem: str) -> CypherPlan | None:
        """A different plan after a failure or an empty result, or None when there is nothing left to try."""
        ...


class CypherRunner(Protocol):
    def run(self, text: str, params: Mapping[str, Any], *, timeout_s: float, max_rows: int) -> list[dict[str, Any]]: ...


class CommunityLookup(Protocol):
    def summaries(self, question: str, limit: int) -> list[tuple[str, str]]:
        """(community title, summary) pairs that best match the question."""
        ...


class TermStatistics(Protocol):
    def weights(self, question_terms: set[str]) -> dict[str, float]:
        """How much each word of the question tells documents apart: a word found everywhere counts little."""
        ...


class EvidenceFocus(Protocol):
    def narrow(self, question: str, evidence: Evidence) -> Evidence: ...
