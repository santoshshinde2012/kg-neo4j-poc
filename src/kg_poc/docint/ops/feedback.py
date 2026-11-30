"""What a person tells the system about an answer: a thumb, or one tap that reports it wrong or missing."""

from __future__ import annotations

from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.ops.gaps import GapEntry, GapLog, GapReason
from kg_poc.ports import Clock


class UnknownAnswerError(ValueError):
    """The answer id was never recorded in the audit trail."""


class FeedbackService:
    """Records a thumbs up or down and logs a gap for a thumbs down."""

    def __init__(self, auditor: Auditor, gaps: GapLog, clock: Clock) -> None:
        """Create the feedback service."""
        self._auditor = auditor
        self._gaps = gaps
        self._clock = clock

    def _question(self, answer_id: str) -> str:
        """Return the question that an answer was given for."""
        for e in self._auditor.events("ask"):
            if e.subject == answer_id:
                return str(e.detail.get("question", ""))
        raise UnknownAnswerError(f"no answer '{answer_id}' in the audit trail")

    def thumb(self, answer_id: str, up: bool, actor: str = "user") -> None:
        """Record a thumbs up or down for an answer."""
        question = self._question(answer_id)
        self._auditor.log("feedback", answer_id, actor=actor, vote="up" if up else "down")
        if not up:
            self.report(answer_id, "thumbs down", actor=actor, question=question)

    def report(self, answer_id: str, note: str, actor: str = "user", question: str | None = None) -> GapEntry:
        """One tap: the answer goes into the gap log with the reason 'reported by a person'."""
        asked = question if question is not None else self._question(answer_id)
        entry = GapEntry(
            f"G{len(self._gaps.entries()) + 1:04d}", self._clock.now_iso(), asked, GapReason.REPORTED, answer_id, note
        )
        self._gaps.add(entry)
        self._auditor.log("report", answer_id, actor=actor, gap=entry.id, note=note)
        return entry
