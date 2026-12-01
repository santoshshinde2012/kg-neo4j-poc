"""Answers a question from the documents: route, gather, write, check, then let the policy decide how far to commit."""

from __future__ import annotations

import itertools
import time
from collections.abc import Mapping, Sequence
from dataclasses import replace

from kg_poc.docint.access import AccessGuard, Requester
from kg_poc.docint.qa.model import AskContext, Claim, DocAnswer, Evidence, EvidenceItem, Review, Route, Rung
from kg_poc.docint.qa.ports import (
    Ambiguity,
    AnswerObserver,
    AnswerPolicy,
    AnswerWriter,
    ClaimChecking,
    ConflictFinding,
    EvidenceFocus,
    GeneralKnowledge,
    PathHandler,
    QueryRewriter,
    QuestionRouter,
    TermStatistics,
)
from kg_poc.docint.qa.terms import terms

FALLBACK_PATH = "simple_fact"


class NullObserver:
    """Observer that ignores every answer."""

    def observe(self, answer: DocAnswer) -> None:  # noqa: ARG002
        """Observe one finished answer."""
        return


class DocQuestionAnswerer:
    """The steps are fixed; every step is a port, so each can be replaced alone."""

    def __init__(
        self,
        *,
        access: AccessGuard,
        router: QuestionRouter,
        handlers: Sequence[PathHandler],
        writer: AnswerWriter,
        checker: ClaimChecking,
        policy: AnswerPolicy,
        conflicts: ConflictFinding,
        ambiguity: Ambiguity,
        rewriter: QueryRewriter,
        general: GeneralKnowledge,
        statistics: TermStatistics,
        focus: EvidenceFocus,
        observer: AnswerObserver | None = None,
    ) -> None:
        """Create the document question answerer."""
        self._access = access
        self._router = router
        self._handlers: Mapping[str, PathHandler] = {h.path: h for h in handlers}
        self._writer = writer
        self._checker = checker
        self._policy = policy
        self._conflicts = conflicts
        self._ambiguity = ambiguity
        self._rewriter = rewriter
        self._general = general
        self._statistics = statistics
        self._focus = focus
        self._observer = observer or NullObserver()
        self._counter = itertools.count(1)

    @property
    def paths(self) -> list[str]:
        """Return the names of the answer paths."""
        return sorted(self._handlers)

    def ask(self, question: str, *, as_of: str | None = None, requester: Requester | None = None) -> DocAnswer:
        """Answer a question as of a date, for a requester. With no requester nothing can be read."""
        if not question.strip():
            raise ValueError("a question is needed")
        started = time.perf_counter()
        ctx = AskContext(as_of, self._access.scope(requester))
        notes: list[str] = []
        route, evidence = self._first_evidence(question, ctx, notes)
        answer = self._decide(question, route, evidence, ctx, retried=False)
        if answer.rung is Rung.DECLINE and not answer.choices:
            rewritten = self._rewriter.rewrite(question)
            if rewritten and rewritten != question:
                again = self._decide(rewritten, route, self._gather(FALLBACK_PATH, rewritten, ctx), ctx, retried=True)
                if again.rung is not Rung.DECLINE or not evidence:
                    notes.append("the question was rewritten once and searched again")
                    answer = replace(again, question=question)
        answer = replace(
            answer,
            notes=tuple(dict.fromkeys([*answer.notes, *notes])),
            answer_id=f"A{next(self._counter):04d}-{time.time_ns() % 1_000_000:06d}",
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
            asked_by=requester.user if requester else "",
            caller=requester.caller if requester else "",
            basis=requester.basis if requester else "",
            groups=tuple(sorted(requester.groups)) if requester else (),
            membership=requester.membership if requester else "",
        )
        self._observer.observe(answer)
        return answer

    def _first_evidence(self, question: str, ctx: AskContext, notes: list[str]) -> tuple[Route, Evidence]:
        """Route the question and gather the first evidence."""
        route = self._router.route(question)
        evidence = self._gather(route.path, question, ctx)
        notes.extend(evidence.notes)
        if not evidence and route.path != FALLBACK_PATH:
            notes.append(f"the {route.path} path found nothing, so plain search was tried")
            route = Route(FALLBACK_PATH, f"{route.reason}; fell back to search")
            evidence = self._gather(FALLBACK_PATH, question, ctx)
        return route, evidence

    def _decide(self, question: str, route: Route, evidence: Evidence, ctx: AskContext, *, retried: bool) -> DocAnswer:
        """Review the evidence and decide the answer, retrying once when it is weak."""
        numbered = _numbered(evidence, self._statistics.weights(terms(question), ctx.scope))
        focused = self._focus.narrow(question, numbered)
        return self._policy.decide(self._review(question, route, focused, ctx, retried=retried))

    def _gather(self, path: str, question: str, ctx: AskContext) -> Evidence:
        """Gather evidence along one path."""
        handler = self._handlers.get(path)
        if handler is None:
            return Evidence(notes=(f"no handler for the {path} path",))
        return handler.gather(question, ctx)

    def _review(self, question: str, route: Route, evidence: Evidence, ctx: AskContext, *, retried: bool) -> Review:
        """Write the claims and check them against the evidence."""
        claims: list[Claim] = self._writer.write(question, evidence) if evidence else []
        kept, removed = self._checker.check(claims, evidence)
        conflicts = tuple(self._conflicts.find(evidence))
        choices = self._ambiguity.choices(question, evidence)
        general = None if kept else self._general.answer(question)
        return Review(
            question=question,
            route=route,
            evidence=evidence,
            claims=tuple(kept),
            removed=tuple(removed),
            conflicts=conflicts,
            choices=choices,
            ctx=ctx,
            retried=retried,
            general=general,
        )


def _numbered(evidence: Evidence, weights: Mapping[str, float]) -> Evidence:
    """Number the evidence items so claims can cite them."""
    items: list[EvidenceItem] = [replace(item, id=f"E{n}") for n, item in enumerate(evidence.items, start=1)]
    return Evidence(tuple(items), evidence.notes, evidence.searched, weights)
