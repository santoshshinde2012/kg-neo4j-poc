"""Ports of question answering. Each is small, so a router, a handler, a writer or a policy can be replaced alone."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from kg_poc.docint.access import Scope
from kg_poc.docint.qa.model import AskContext, Claim, Conflict, DocAnswer, Evidence, Review, Route


class CypherError(Exception):
    """A query failed or ran past its limits. The message is safe to show and to hand back to the planner."""


class QuestionRouter(Protocol):
    """Port for the question router."""

    def route(self, question: str) -> Route:
        """Choose the answer path for the question."""


class PathHandler(Protocol):
    """Gathers evidence for one path. Register a handler for a path; the service does not change."""

    @property
    def path(self) -> str:
        """Return the name of the path this handler serves."""

    def gather(self, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence for the question along this path."""


class QueryRewriter(Protocol):
    """Port for the query rewriter."""

    def rewrite(self, question: str) -> str:
        """Rewrite the question into a clearer search query."""


class AnswerWriter(Protocol):
    """Turns evidence into claims, each citing evidence ids. A claim without an id is not allowed."""

    def write(self, question: str, evidence: Evidence) -> list[Claim]:
        """Write cited claims from the evidence."""


class AnswerPolicy(Protocol):
    """Decides, from checks outside the model, how far the system may commit."""

    def decide(self, review: Review) -> DocAnswer:
        """Decide the answer-ladder rung for the reviewed evidence."""


class ClaimChecking(Protocol):
    """Port for the claim checking."""

    def check(self, claims: Sequence[Claim], evidence: Evidence) -> tuple[list[Claim], list[Claim]]:
        """(kept, removed). A claim stays only when the evidence it cites supports it."""
        ...


class ConflictFinding(Protocol):
    """Port for the conflict finding."""

    def find(self, evidence: Evidence) -> list[Conflict]:
        """Find conflicts in the evidence."""


class Ambiguity(Protocol):
    """Port for the ambiguity."""

    def choices(self, question: str, evidence: Evidence) -> tuple[str, ...]:
        """Two or three ways to read the question, or nothing when it is clear enough."""
        ...


class GeneralKnowledge(Protocol):
    """Port for the general knowledge."""

    def answer(self, question: str) -> str | None:
        """Answer from general knowledge, or return None when this source is off."""


class AnswerObserver(Protocol):
    """Called once per answer. Audit and the gap log hook in here without the service knowing about them."""

    def observe(self, answer: DocAnswer) -> None:
        """Observe one finished answer."""


class CypherPlan(Protocol):
    """Port for the Cypher plan."""

    @property
    def text(self) -> str:
        """Return the query text."""

    @property
    def params(self) -> Mapping[str, Any]:
        """Return the query parameters."""

    @property
    def template(self) -> str:
        """Return the name of the template the plan came from."""

    @property
    def describe(self) -> str:
        """What the rows are, in words, for the answer ("contracts that Acme Corp is party to")."""
        ...


class CypherPlanner(Protocol):
    """Port for the Cypher planner."""

    def plan(self, question: str, scope: Scope) -> CypherPlan | None:
        """Plan a query for the question using only what the scope may see, or return None."""

    def revise(self, plan: CypherPlan, problem: str) -> CypherPlan | None:
        """A different plan after a failure or an empty result, or None when there is nothing left to try."""
        ...


class CypherRunner(Protocol):
    """Port for the Cypher runner."""

    def run(self, text: str, params: Mapping[str, Any], *, timeout_s: float, max_rows: int) -> list[dict[str, Any]]:
        """Run a read-only query with a time limit and a row cap, and return its rows."""


class CommunityLookup(Protocol):
    """Port for the community lookup."""

    def summaries(self, question: str, limit: int, scope: Scope) -> list[tuple[str, str]]:
        """(community title, summary) pairs that best match the question.

        A community that draws on a document the scope may not read is left out whole.
        """
        ...


class TermStatistics(Protocol):
    """Port for the term statistics."""

    def weights(self, question_terms: set[str], scope: Scope) -> dict[str, float]:
        """How much each word of the question tells documents apart: a word found everywhere counts little."""
        ...


class EvidenceFocus(Protocol):
    """Port for the evidence focus."""

    def narrow(self, question: str, evidence: Evidence) -> Evidence:
        """Narrow the evidence to the documents the question names."""
