"""The question-answering workflow (the hybrid design article, "Practical Walk-through: answering one question").

route -> pin one release -> hand the question to the handler for its intent -> add what every answer carries.
Pinning, name resolution and each intent live in their own classes; this one only sequences them.
"""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.answering.intents import IntentHandler
from kg_poc.answering.pinning import ReleasePinner
from kg_poc.domain.answers import Answer, AnswerStatus
from kg_poc.domain.questions import UseContext
from kg_poc.ports import QuestionRouter

UNCHECKED_SOURCES = (
    "Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) "
    "are not indexed in this slice and were not checked.",
)
UNSUPPORTED_NOTE = (
    "Supported forms: 'Which appliances can cook <food> in <mode> mode[, and at what temperature]?' "
    "and 'What does the <appliance> manual say about <topic>?'"
)


class QuestionAnswerer:
    """Answers a question: route, pin the release, run the intent handler, record the trace."""

    def __init__(self, *, router: QuestionRouter, pinner: ReleasePinner, handlers: Sequence[IntentHandler]) -> None:
        """Create the question answerer."""
        self._router = router
        self._pinner = pinner
        self._handlers = {h.intent: h for h in handlers}

    def answer(self, text: str, context: UseContext, release_id: str | None = None) -> Answer:
        """Answer one question against a release."""
        pin = self._pinner.pin(release_id)
        if isinstance(pin, Answer):
            return Answer(question=text, status=pin.status, release_id=pin.release_id, notes=pin.notes)
        question = self._router.route(text)
        handler = self._handlers.get(question.intent)
        if handler is None:
            answer = Answer(
                question=text,
                status=AnswerStatus.UNSUPPORTED_QUESTION,
                release_id=pin.release_id,
                notes=(UNSUPPORTED_NOTE,),
            )
        else:
            answer = handler.handle(question, context, pin.release_id)
        return Answer(
            question=answer.question,
            status=answer.status,
            release_id=answer.release_id,
            findings=answer.findings,
            withheld=answer.withheld,
            citations=answer.citations,
            missing_context=answer.missing_context,
            candidates=answer.candidates,
            notes=pin.notes + answer.notes,
            unchecked_sources=UNCHECKED_SOURCES,
            temperature_requested=question.wants_temperature,
        )
