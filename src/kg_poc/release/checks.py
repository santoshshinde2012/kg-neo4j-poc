"""Release gates. Each check is a small class; new gates are added by registering a factory."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kg_poc.domain.answers import Answer, AnswerStatus
from kg_poc.domain.ontology import LOOKUP_RELATIONSHIPS, RELATIONSHIPS
from kg_poc.domain.questions import UseContext
from kg_poc.domain.release import CheckResult
from kg_poc.ingest.pipeline import BuildResult
from kg_poc.ports import AssertionEvidence, GraphInspector, PassageRetriever, ReleaseCheck


class DocumentCoverageCheck:
    """Every catalog document is either read or explicitly reported as unsupported. Nothing disappears silently."""

    name = "document-coverage"

    def __init__(self, build: BuildResult) -> None:
        """Create the document coverage check."""
        self._build = build

    def run(self, release_id: str) -> CheckResult:  # noqa: ARG002 - build-scoped check
        """Run this gate against the release and return its result."""
        r = self._build.report
        accounted = set(r.documents_read) | {u.doc_version_id for u in r.unsupported}
        missing = sorted(set(self._build.expected_documents) - accounted)
        ok = not missing and bool(r.documents_read)
        detail = f"{len(r.documents_read)} read, {len(r.unsupported)} unsupported and reported" + (
            f", unaccounted: {missing}" if missing else ""
        )
        return CheckResult(self.name, ok, detail)


class ReviewQueueCheck:
    """Non-blocking: reports what was held for review so the queue is visible at release time."""

    name = "review-queue"

    def __init__(self, build: BuildResult) -> None:
        """Create the review queue check."""
        self._build = build

    def run(self, release_id: str) -> CheckResult:  # noqa: ARG002 - build-scoped check
        """Run this gate against the release and return its result."""
        r = self._build.report
        return CheckResult(
            self.name,
            True,
            f"{len(r.held_for_review)} instruction(s) held, "
            f"{len(r.unsupported)} file(s) unsupported, {len(r.warnings)} warning(s)",
            blocking=False,
        )


class GraphIntegrityCheck:
    """Gate: the graph has no broken links."""

    name = "graph-integrity"

    def __init__(self, build: BuildResult, graph: GraphInspector) -> None:
        """Create the graph integrity check."""
        self._build = build
        self._graph = graph

    def run(self, release_id: str) -> CheckResult:
        """Run this gate against the release and return its result."""
        stats = self._graph.integrity(release_id)
        allowed = {r.type for r in RELATIONSHIPS} | LOOKUP_RELATIONSHIPS
        problems = []
        if stats.instructions != len(self._build.batch.instructions):
            problems.append(f"{stats.instructions} instructions in graph, {len(self._build.batch.instructions)} built")
        if stats.documents != len(self._build.batch.documents):
            problems.append(f"{stats.documents} documents in graph, {len(self._build.batch.documents)} built")
        if stats.incomplete_instructions:
            problems.append(f"{stats.incomplete_instructions} instructions missing a required relationship")
        unknown = sorted(set(stats.relationship_types) - allowed)
        if unknown:
            problems.append(f"relationship types outside the contract: {unknown}")
        detail = "; ".join(problems) or (
            f"{stats.instructions} instructions, {stats.entities} entities, "
            f"{stats.documents} documents, contract relationships only"
        )
        return CheckResult(self.name, not problems, detail)


class EvidenceAlignmentCheck:
    """Every published assertion must be supported by a passage with the same evidence identity in this release."""

    name = "evidence-alignment"

    def __init__(self, graph: GraphInspector, evidence: AssertionEvidence) -> None:
        """Create the evidence alignment check."""
        self._graph = graph
        self._evidence = evidence

    def run(self, release_id: str) -> CheckResult:
        """Run this gate against the release and return its result."""
        failures = []
        instructions = self._graph.instructions(release_id)
        for u in instructions:
            result, _ = self._evidence.join(release_id, u)
            if not result.supported:
                failures.append(f"{u.evidence.short()}: {result.failures[0]}")
        detail = f"{len(instructions) - len(failures)}/{len(instructions)} assertions supported"
        if failures:
            detail += "; first failures: " + " | ".join(failures[:3])
        return CheckResult(self.name, not failures and bool(instructions), detail)


class RetrievalVisibilityCheck:
    """Verify retrieval independently: each document read must be queryable in the candidate passage index."""

    name = "retrieval-visibility"

    def __init__(self, build: BuildResult, passages: PassageRetriever) -> None:
        """Create the retrieval visibility check."""
        self._build = build
        self._passages = passages

    def run(self, release_id: str) -> CheckResult:
        """Run this gate against the release and return its result."""
        missing = []
        for doc_version_id in self._build.report.documents_read:
            probe = next((p.text for p in self._build.passages if p.evidence.doc_version_id == doc_version_id), "")
            if not probe or not self._passages.search(release_id, probe[:200], [doc_version_id], 1):
                missing.append(doc_version_id)
        detail = (
            f"{len(self._build.report.documents_read) - len(missing)}/{len(self._build.report.documents_read)} "
            "documents queryable" + (f"; not queryable: {missing}" if missing else "")
        )
        return CheckResult(self.name, not missing, detail)


class GoldenAnswerer(Protocol):
    """Port for the golden answerer."""

    def answer(self, text: str, context: UseContext, release_id: str | None = None) -> Answer:
        """Answer one question against a release."""


@dataclass(frozen=True, slots=True)
class GoldenCase:
    """A golden question with the answer it must give."""

    question: str
    context: UseContext
    status: AnswerStatus
    appliances: frozenset[str] | None
    temperatures: dict[str, str]


def load_golden(path: Path) -> list[GoldenCase]:
    """Load the golden questions from a file."""
    cases = []
    for item in json.loads(path.read_text(encoding="utf-8")):
        ctx = item.get("context", {})
        cases.append(
            GoldenCase(
                question=item["question"],
                context=UseContext(ctx.get("region"), ctx.get("accessory"), ctx.get("cook_time")),
                status=AnswerStatus(item["status"]),
                appliances=frozenset(item["appliances"]) if "appliances" in item else None,
                temperatures=dict(item.get("temperatures", {})),
            )
        )
    return cases


class GoldenQuestionsCheck:
    """Gate: the golden questions still get the right answers."""

    name = "golden-questions"

    def __init__(self, cases: list[GoldenCase], answerer: GoldenAnswerer) -> None:
        """Create the golden questions check."""
        self._cases = cases
        self._answerer = answerer

    def run(self, release_id: str) -> CheckResult:
        """Run this gate against the release and return its result."""
        failures = []
        for case in self._cases:
            answer = self._answerer.answer(case.question, case.context, release_id=release_id)
            got_appliances = frozenset(f.instruction.appliance_id for f in answer.findings)
            got_rates = {
                f.instruction.appliance_id: f"{f.instruction.temperature_text} {f.instruction.unit}"
                for f in answer.findings
            }
            if answer.status is not case.status:
                failures.append(f"'{case.question}': expected {case.status.value}, got {answer.status.value}")
            elif case.appliances is not None and got_appliances != case.appliances:
                failures.append(f"'{case.question}': expected {sorted(case.appliances)}, got {sorted(got_appliances)}")
            elif any(got_rates.get(p) != r for p, r in case.temperatures.items()):
                failures.append(f"'{case.question}': expected temperatures {case.temperatures}, got {got_rates}")
        detail = f"{len(self._cases) - len(failures)}/{len(self._cases)} passed"
        if failures:
            detail += "; " + " | ".join(failures[:3])
        return CheckResult(self.name, not failures and bool(self._cases), detail)


CheckFactory = Callable[[BuildResult, Path], ReleaseCheck]
