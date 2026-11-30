"""One handler per question intent. A new intent is a new handler passed to the answerer; nothing else changes."""

from __future__ import annotations

from collections import defaultdict
from typing import Protocol

from kg_poc.answering.names import NameResolver
from kg_poc.domain.answers import Answer, AnswerStatus, Citation, Finding
from kg_poc.domain.model import Entity, EntityKind, UseInstruction
from kg_poc.domain.questions import Intent, RoutedQuestion, UseContext
from kg_poc.ingest.extract.text import normalize
from kg_poc.ports import AssertionEvidence, EntityLookup, GuidanceQuery, PassageRetriever


class IntentHandler(Protocol):
    """Port for the intent handler."""

    intent: Intent

    def handle(self, question: RoutedQuestion, context: UseContext, release_id: str) -> Answer:
        """Answer a question of this intent from the pinned release."""


class WhichAppliancesHandler:
    """Answer "Which appliances can cook <food> in <mode> mode?": the graph answers first, passages must support it."""

    intent = Intent.WHICH_APPLIANCES

    def __init__(
        self,
        names: NameResolver,
        *,
        entities: EntityLookup,
        guidance: GuidanceQuery,
        passages: PassageRetriever,
        evidence: AssertionEvidence,
        passages_per_question: int = 3,
    ) -> None:
        """Create the which appliances handler."""
        self._names = names
        self._entities = entities
        self._guidance = guidance
        self._passages = passages
        self._evidence = evidence
        self._limit = passages_per_question

    def handle(self, question: RoutedQuestion, context: UseContext, release_id: str) -> Answer:
        """Answer which appliances can cook a food in a mode."""
        q, ctx, rid = question, context, release_id
        if q.food is None or q.mode is None:
            raise ValueError("a 'which' question needs a food and a mode")
        food = self._names.resolve(rid, EntityKind.FOOD, q.food)
        if isinstance(food, Answer):
            return _with_question(food, q.text)
        mode = self._names.resolve(rid, EntityKind.MODE, q.mode)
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
        """Join one instruction with its appliance and manual into a finding."""
        result, passage = self._evidence.join(rid, u)
        citation = Citation(passage.passage_id, passage.evidence, passage.text) if passage else None
        return Finding(u, self._entities.appliance_name(rid, u.appliance_id) or u.appliance_id, result, citation)

    def _no_assertion(self, q: RoutedQuestion, rid: str, food: Entity, mode: Entity, ctx: UseContext) -> Answer:
        """Build the answer for a question the data does not state."""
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


class WhatDoesItSayHandler:
    """Answer "What does the <appliance> manual say about <topic>?": documents first, scoped by what the graph knows."""

    intent = Intent.WHAT_DOES_IT_SAY

    def __init__(
        self, names: NameResolver, guidance: GuidanceQuery, passages: PassageRetriever, passages_per_question: int = 3
    ) -> None:
        """Create the what does it say handler."""
        self._names = names
        self._guidance = guidance
        self._passages = passages
        self._limit = passages_per_question

    def handle(self, question: RoutedQuestion, context: UseContext, release_id: str) -> Answer:
        """Answer what a manual says about a topic."""
        q, ctx, rid = question, context, release_id
        if q.appliance is None or q.topic is None:
            raise ValueError("a 'what does it say' question needs an appliance and a topic")
        appliance = self._names.resolve(rid, EntityKind.APPLIANCE, q.appliance)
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


EMPTY_GRAPH_NOTE = (
    "No matching extracted assertion was found in this release. "
    "That is not evidence that the manual has no such instruction."
)


def _citations(findings: tuple[Finding, ...]) -> tuple[Citation, ...]:
    """Collect the unique citations behind the findings."""
    return tuple(f.citation for f in findings if f.citation)


def _missing_context(ctx: UseContext, supported: tuple[Finding, ...]) -> list[str]:
    """List the context fields the question still needs."""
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
    """Return the answer with the question text filled in."""
    return Answer(text, answer.status, answer.release_id, candidates=answer.candidates, notes=answer.notes)
