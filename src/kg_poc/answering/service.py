"""The question-answering workflow (the hybrid design article, "Practical Walk-through: answering one question").

route -> resolve names -> query the graph -> retrieve the passage scoped by the graph result -> check support ->
answer with evidence, or say exactly what is missing. Each request pins one release and passes it to every read.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from kg_poc.domain.answers import Answer, AnswerStatus, Citation, Finding
from kg_poc.domain.model import Entity, EntityKind, UseInstruction
from kg_poc.domain.questions import Intent, RoutedQuestion, UseContext
from kg_poc.domain.release import ReleaseStatus
from kg_poc.ingest.extract.text import normalize
from kg_poc.ports import (
    AssertionEvidence,
    EntityLookup,
    GuidanceQuery,
    PassageRetriever,
    QuestionRouter,
    ReleaseReader,
)

UNCHECKED_SOURCES = (
    "Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) "
    "are not indexed in this slice and were not checked.",
)
EMPTY_GRAPH_NOTE = (
    "No matching extracted assertion was found in this release. "
    "That is not evidence that the manual has no such instruction."
)


@dataclass(frozen=True, slots=True)
class _Pin:
    release_id: str
    notes: tuple[str, ...]


class QuestionAnswerer:
    def __init__(
        self,
        *,
        router: QuestionRouter,
        entities: EntityLookup,
        guidance: GuidanceQuery,
        passages: PassageRetriever,
        evidence: AssertionEvidence,
        releases: ReleaseReader,
        passages_per_question: int = 3,
    ) -> None:
        self._router = router
        self._entities = entities
        self._guidance = guidance
        self._passages = passages
        self._evidence = evidence
        self._releases = releases
        self._limit = passages_per_question

    def answer(self, text: str, context: UseContext, release_id: str | None = None) -> Answer:
        pin = self._pin(release_id)
        if isinstance(pin, Answer):
            return Answer(question=text, status=pin.status, release_id=pin.release_id, notes=pin.notes)
        question = self._router.route(text)
        if question.intent is Intent.WHICH_APPLIANCES:
            answer = self._which(question, context, pin.release_id)
        elif question.intent is Intent.WHAT_DOES_IT_SAY:
            answer = self._what(question, context, pin.release_id)
        else:
            answer = Answer(
                question=text,
                status=AnswerStatus.UNSUPPORTED_QUESTION,
                release_id=pin.release_id,
                notes=(
                    "Supported forms: 'Which appliances can cook <food> in <mode> mode[, and at what temperature]?' "
                    "and 'What does the <appliance> manual say about <topic>?'",
                ),
            )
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

    # ------------------------------------------------------------------ release pinning

    def _pin(self, release_id: str | None) -> _Pin | Answer:
        record = self._releases.get(release_id) if release_id else self._releases.active()
        if record is None:
            reason = f"release {release_id} does not exist" if release_id else "no release is active yet (run seed)"
            return Answer("", AnswerStatus.EVIDENCE_UNAVAILABLE, release_id, notes=(reason,))
        rid = record.manifest.release_id
        missing = [
            name
            for name, ok in (("graph", self._entities.has_release(rid)), ("passages", self._passages.has_release(rid)))
            if not ok
        ]
        if missing:
            return Answer(
                "",
                AnswerStatus.EVIDENCE_UNAVAILABLE,
                rid,
                notes=(
                    f"release {rid} is not readable in: {', '.join(missing)}. "
                    "Not mixing evidence from another release.",
                ),
            )
        notes: tuple[str, ...] = ()
        if record.status is not ReleaseStatus.ACTIVE:
            notes = (f"Pinned to non-active release {rid} ({record.status.value}) for inspection.",)
        return _Pin(rid, notes)

    # ------------------------------------------------------------------ name resolution

    def _resolve(self, rid: str, kind: EntityKind, name: str) -> Entity | Answer:
        found = self._entities.find_entities(rid, kind, name)
        if len(found) == 1:
            return found[0]
        if not found:
            return Answer("", AnswerStatus.UNKNOWN_NAME, rid, notes=(f"'{name}' does not match any {kind.value}.",))
        return Answer(
            "",
            AnswerStatus.AMBIGUOUS_NAME,
            rid,
            candidates={name: tuple(f"{e.id} ({e.name})" for e in found)},
            notes=(f"'{name}' matches {len(found)} {kind.value} entities; choose one instead of letting us guess.",),
        )

    # ------------------------------------------------------------------ "which" questions (graph first)

    def _which(self, q: RoutedQuestion, ctx: UseContext, rid: str) -> Answer:
        if q.food is None or q.mode is None:
            raise ValueError("a 'which' question needs a food and a mode")
        food = self._resolve(rid, EntityKind.FOOD, q.food)
        if isinstance(food, Answer):
            return _with_question(food, q.text)
        mode = self._resolve(rid, EntityKind.MODE, q.mode)
        if isinstance(mode, Answer):
            return _with_question(mode, q.text)

        instructions = self._guidance.find_guidance(rid, food.id, mode.id, ctx.region)
        if ctx.accessory:
            instructions = [u for u in instructions if normalize(u.accessory) == normalize(ctx.accessory)]
        if not instructions:
            return self._no_assertion(q, rid, food, mode, ctx)

        findings = [self._join(rid, u) for u in instructions]
        supported = tuple(f for f in findings if f.support.supported)
        withheld = tuple(f for f in findings if not f.support.supported)
        if not supported:
            return Answer(
                q.text,
                AnswerStatus.WITHHELD,
                rid,
                withheld=withheld,
                notes=(
                    "Graph assertions were found, but no source passage supports them. Nothing is stated from them.",
                ),
            )
        if q.wants_temperature:
            return self._temperature_answer(q, ctx, rid, supported, withheld)
        notes: tuple[str, ...] = ()
        if ctx.region is None:
            regions = sorted({f.instruction.region for f in supported})
            notes = (f"Manuals are region specific; this covers indexed regions {regions}.",)
        return Answer(
            q.text,
            AnswerStatus.ANSWERED,
            rid,
            findings=supported,
            withheld=withheld,
            citations=_citations(supported),
            notes=notes,
        )

    def _temperature_answer(
        self,
        q: RoutedQuestion,
        ctx: UseContext,
        rid: str,
        supported: tuple[Finding, ...],
        withheld: tuple[Finding, ...],
    ) -> Answer:
        """A temperature depends on context: ask for the context that changes it instead of choosing for the user."""
        missing = list(_missing_context(ctx, supported))
        notes = []
        if ctx.cook_time:
            notes.append(
                "Cook time is shown as the manual states it; it was not matched against the cook time you gave."
            )
        status = AnswerStatus.ANSWERED
        if missing:
            status = AnswerStatus.NEEDS_CONTEXT
            notes.append("Showing conditional manual entries only. No temperature is stated for a specific setup.")
        return Answer(
            q.text,
            status,
            rid,
            findings=supported,
            withheld=withheld,
            citations=_citations(supported),
            missing_context=tuple(missing),
            notes=tuple(notes),
        )

    def _join(self, rid: str, u: UseInstruction) -> Finding:
        result, passage = self._evidence.join(rid, u)
        citation = Citation(passage.passage_id, passage.evidence, passage.text) if passage else None
        return Finding(u, self._entities.appliance_name(rid, u.appliance_id) or u.appliance_id, result, citation)

    def _no_assertion(self, q: RoutedQuestion, rid: str, food: Entity, mode: Entity, ctx: UseContext) -> Answer:
        scope = []
        if ctx.region:
            scope.append(f"region {ctx.region}")
        if ctx.accessory:
            scope.append(f"accessory '{ctx.accessory}'")
        notes = [EMPTY_GRAPH_NOTE + (f" Scope: {', '.join(scope)}." if scope else "")]
        leads = self._passages.search(rid, f"{food.name} {mode.name}", None, self._limit)
        leads = [
            h
            for h in leads
            if normalize(food.name) in normalize(h.passage.text) and normalize(mode.name) in normalize(h.passage.text)
        ]
        if leads:
            notes.append(
                f"Document search found {len(leads)} passage(s) naming both; they are leads for review, "
                "not a supported answer."
            )
        citations = tuple(Citation(h.passage.passage_id, h.passage.evidence, h.passage.text) for h in leads)
        return Answer(q.text, AnswerStatus.NO_EXTRACTED_ASSERTION, rid, citations=citations, notes=tuple(notes))

    # ------------------------------------------------------------------ "what does it say" (documents first)

    def _what(self, q: RoutedQuestion, ctx: UseContext, rid: str) -> Answer:
        if q.appliance is None or q.topic is None:
            raise ValueError("a 'what does it say' question needs an appliance and a topic")
        appliance = self._resolve(rid, EntityKind.APPLIANCE, q.appliance)
        if isinstance(appliance, Answer):
            return _with_question(appliance, q.text)
        manuals = self._guidance.manuals_for_appliance(rid, appliance.id)
        if ctx.region:
            manuals = [d for d in manuals if d.region == ctx.region]
        if not manuals:
            return Answer(
                q.text,
                AnswerStatus.NO_EXTRACTED_ASSERTION,
                rid,
                notes=(
                    f"No indexed manual version for {appliance.name} in this release"
                    + (f" and region {ctx.region}." if ctx.region else "."),
                ),
            )
        hits = self._passages.search(rid, q.topic, [d.version_id for d in manuals], self._limit)
        if not hits:
            return Answer(
                q.text,
                AnswerStatus.NO_EXTRACTED_ASSERTION,
                rid,
                notes=(f"No passage about '{q.topic}' in {', '.join(d.version_id for d in manuals)}.",),
            )
        citations = tuple(Citation(h.passage.passage_id, h.passage.evidence, h.passage.text) for h in hits)
        return Answer(
            q.text,
            AnswerStatus.ANSWERED,
            rid,
            citations=citations,
            notes=(f"Passages are quoted from {', '.join(d.version_id for d in manuals)} only (scoped by the graph).",),
        )


def _citations(findings: tuple[Finding, ...]) -> tuple[Citation, ...]:
    return tuple(f.citation for f in findings if f.citation)


def _missing_context(ctx: UseContext, supported: tuple[Finding, ...]) -> list[str]:
    missing: list[str] = []
    if ctx.region is None:
        missing.append(
            "region: manuals are written per region (power supply, accessories, safety rules), "
            "so a temperature needs the region"
        )
    if ctx.accessory is None:
        accessories: dict[str, set[str]] = defaultdict(set)
        for f in supported:
            accessories[f.appliance_name].add(f.instruction.accessory)
        varied = {p: sorted(m) for p, m in sorted(accessories.items()) if len({normalize(x) for x in m}) > 1}
        if varied:
            missing.append(
                "accessory: " + "; ".join(f"{p} has separate entries for {' and '.join(m)}" for p, m in varied.items())
            )
    return missing


def _with_question(answer: Answer, text: str) -> Answer:
    return Answer(text, answer.status, answer.release_id, candidates=answer.candidates, notes=answer.notes)
