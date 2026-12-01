"""Observers of answers: they write the audit trail and the gap log. The answerer knows only the observer port."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.ops.gaps import GapEntry, GapLog, reason_for
from kg_poc.docint.privacy.redaction import BlockRedactor
from kg_poc.docint.qa.model import DocAnswer
from kg_poc.docint.qa.ports import AnswerObserver
from kg_poc.ports import Clock


class AuditingObserver:
    """One 'ask' event per answer. The question is masked first, so the trail holds no personal data."""

    def __init__(self, auditor: Auditor, redactor: BlockRedactor, actor: str = "user") -> None:
        """Create the auditing observer."""
        self._auditor = auditor
        self._redactor = redactor
        self._actor = actor

    def observe(self, answer: DocAnswer) -> None:
        """Observe one finished answer."""
        question, _ = self._redactor.redact(answer.question)
        self._auditor.log(
            "ask",
            answer.answer_id,
            actor=answer.asked_by or self._actor,
            caller=answer.caller,
            basis=answer.basis,
            groups=list(answer.groups),
            membership=answer.membership,
            question=question,
            rung=answer.rung.name,
            path=answer.route.path,
            cause=answer.cause.name if answer.cause else "",
            elapsed_ms=answer.elapsed_ms,
            claims=len(answer.claims),
            unsupported=answer.unsupported,
            sources=sorted({i.doc_id for i in answer.evidence if i.doc_id}),
        )


class GapObserver:
    """Every answer that is a gap goes to the gap log with its reason."""

    def __init__(self, gaps: GapLog, clock: Clock, redactor: BlockRedactor) -> None:
        """Create the gap observer."""
        self._gaps = gaps
        self._clock = clock
        self._redactor = redactor

    def observe(self, answer: DocAnswer) -> None:
        """Observe one finished answer."""
        reason = reason_for(answer)
        if reason is None:
            return
        question, _ = self._redactor.redact(answer.question)
        n = len(self._gaps.entries()) + 1
        self._gaps.add(GapEntry(f"G{n:04d}", self._clock.now_iso(), question, reason, answer.answer_id))


class CompositeObserver:
    """Passes each finished answer to several observers."""

    def __init__(self, observers: Sequence[AnswerObserver]) -> None:
        """Create the composite observer."""
        self._observers = tuple(observers)

    def observe(self, answer: DocAnswer) -> None:
        """Observe one finished answer."""
        for o in self._observers:
            o.observe(answer)
