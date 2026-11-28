"""The question-answering workflow (article 052, "Practical Walk-through: answering one question").

route -> resolve names -> query the graph -> retrieve the passage scoped by the graph result -> check support ->
answer with evidence, or say exactly what is missing. Each request pins one release and passes it to every read.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from kg_poc.domain.answers import Answer, AnswerStatus, Citation, Finding
from kg_poc.domain.model import Entity, EntityKind, UseInstruction
from kg_poc.domain.questions import ApplicationContext, Intent, RoutedQuestion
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
    "Additional sources a label can direct readers to (for example endangered species bulletins or state "
    "restrictions) are not indexed in this slice and were not checked.",
)
EMPTY_GRAPH_NOTE = (
    "No matching extracted assertion was found in this release. That is not evidence that no labeled use exists."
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

    def answer(self, text: str, context: ApplicationContext, release_id: str | None = None) -> Answer:
        pin = self._pin(release_id)
        if isinstance(pin, Answer):
            return Answer(question=text, status=pin.status, release_id=pin.release_id, notes=pin.notes)
        question = self._router.route(text)
        if question.intent is Intent.WHICH_PRODUCTS:
            answer = self._which(question, context, pin.release_id)
        elif question.intent is Intent.WHAT_DOES_IT_SAY:
            answer = self._what(question, context, pin.release_id)
        else:
            answer = Answer(
                question=text,
                status=AnswerStatus.UNSUPPORTED_QUESTION,
                release_id=pin.release_id,
                notes=(
                    "Supported forms: 'Which products are labeled for <crop> against <pest>[, and at what rate]?' "
                    "and 'What does the <product> label say about <topic>?'",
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
            rate_requested=question.wants_rate,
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

    def _which(self, q: RoutedQuestion, ctx: ApplicationContext, rid: str) -> Answer:
        if q.crop is None or q.pest is None:
            raise ValueError("a 'which' question needs a crop and a pest")
        crop = self._resolve(rid, EntityKind.CROP, q.crop)
        if isinstance(crop, Answer):
            return _with_question(crop, q.text)
        pest = self._resolve(rid, EntityKind.PEST, q.pest)
        if isinstance(pest, Answer):
            return _with_question(pest, q.text)

        instructions = self._guidance.find_guidance(rid, crop.id, pest.id, ctx.market)
        if ctx.method:
            instructions = [u for u in instructions if normalize(u.method) == normalize(ctx.method)]
        if not instructions:
            return self._no_assertion(q, rid, crop, pest, ctx)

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
        if q.wants_rate:
            return self._rate_answer(q, ctx, rid, supported, withheld)
        notes: tuple[str, ...] = ()
        if ctx.market is None:
            markets = sorted({f.instruction.market for f in supported})
            notes = (f"Labels are market specific; this covers indexed markets {markets}.",)
        return Answer(
            q.text,
            AnswerStatus.ANSWERED,
            rid,
            findings=supported,
            withheld=withheld,
            citations=_citations(supported),
            notes=notes,
        )

    def _rate_answer(
        self,
        q: RoutedQuestion,
        ctx: ApplicationContext,
        rid: str,
        supported: tuple[Finding, ...],
        withheld: tuple[Finding, ...],
    ) -> Answer:
        """A rate is application specific: ask for the context that changes it instead of choosing for the user."""
        missing = list(_missing_context(ctx, supported))
        notes = []
        if ctx.timing:
            notes.append("Timing is shown as the label states it; it was not matched against the timing you gave.")
        status = AnswerStatus.ANSWERED
        if missing:
            status = AnswerStatus.NEEDS_CONTEXT
            notes.append("Showing conditional label entries only. No application-specific rate is stated.")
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
        return Finding(u, self._entities.product_name(rid, u.product_id) or u.product_id, result, citation)

    def _no_assertion(self, q: RoutedQuestion, rid: str, crop: Entity, pest: Entity, ctx: ApplicationContext) -> Answer:
        scope = []
        if ctx.market:
            scope.append(f"market {ctx.market}")
        if ctx.method:
            scope.append(f"method '{ctx.method}'")
        notes = [EMPTY_GRAPH_NOTE + (f" Scope: {', '.join(scope)}." if scope else "")]
        leads = self._passages.search(rid, f"{crop.name} {pest.name}", None, self._limit)
        leads = [
            h
            for h in leads
            if normalize(crop.name) in normalize(h.passage.text) and normalize(pest.name) in normalize(h.passage.text)
        ]
        if leads:
            notes.append(
                f"Document search found {len(leads)} passage(s) naming both; they are leads for review, "
                "not a supported answer."
            )
        citations = tuple(Citation(h.passage.passage_id, h.passage.evidence, h.passage.text) for h in leads)
        return Answer(q.text, AnswerStatus.NO_EXTRACTED_ASSERTION, rid, citations=citations, notes=tuple(notes))

    # ------------------------------------------------------------------ "what does it say" (documents first)

    def _what(self, q: RoutedQuestion, ctx: ApplicationContext, rid: str) -> Answer:
        if q.product is None or q.topic is None:
            raise ValueError("a 'what does it say' question needs a product and a topic")
        product = self._resolve(rid, EntityKind.PRODUCT, q.product)
        if isinstance(product, Answer):
            return _with_question(product, q.text)
        labels = self._guidance.labels_for_product(rid, product.id)
        if ctx.market:
            labels = [d for d in labels if d.market == ctx.market]
        if not labels:
            return Answer(
                q.text,
                AnswerStatus.NO_EXTRACTED_ASSERTION,
                rid,
                notes=(
                    f"No indexed label version for {product.name} in this release"
                    + (f" and market {ctx.market}." if ctx.market else "."),
                ),
            )
        hits = self._passages.search(rid, q.topic, [d.version_id for d in labels], self._limit)
        if not hits:
            return Answer(
                q.text,
                AnswerStatus.NO_EXTRACTED_ASSERTION,
                rid,
                notes=(f"No passage about '{q.topic}' in {', '.join(d.version_id for d in labels)}.",),
            )
        citations = tuple(Citation(h.passage.passage_id, h.passage.evidence, h.passage.text) for h in hits)
        return Answer(
            q.text,
            AnswerStatus.ANSWERED,
            rid,
            citations=citations,
            notes=(f"Passages are quoted from {', '.join(d.version_id for d in labels)} only (scoped by the graph).",),
        )


def _citations(findings: tuple[Finding, ...]) -> tuple[Citation, ...]:
    return tuple(f.citation for f in findings if f.citation)


def _missing_context(ctx: ApplicationContext, supported: tuple[Finding, ...]) -> list[str]:
    missing: list[str] = []
    if ctx.market is None:
        missing.append("market: labels are jurisdictional, so a rate needs the market it applies in")
    if ctx.method is None:
        methods: dict[str, set[str]] = defaultdict(set)
        for f in supported:
            methods[f.product_name].add(f.instruction.method)
        varied = {p: sorted(m) for p, m in sorted(methods.items()) if len({normalize(x) for x in m}) > 1}
        if varied:
            missing.append(
                "application method: "
                + "; ".join(f"{p} has separate entries for {' and '.join(m)}" for p, m in varied.items())
            )
    return missing


def _with_question(answer: Answer, text: str) -> Answer:
    return Answer(text, answer.status, answer.release_id, candidates=answer.candidates, notes=answer.notes)
