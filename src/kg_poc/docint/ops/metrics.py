"""The numbers to watch, all computed from the audit trail and the stores: nothing here keeps a second copy."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from kg_poc.docint.graph.ports import GraphIntegrity, GraphReader
from kg_poc.docint.ops.audit import AuditEvent
from kg_poc.docint.ports import DocReader

SUPER_NODE_FACTS = 50  # an entity with more facts than this is a super node that slows every walk through it
COST_PER_CPU_HOUR = 0.10  # an assumption in US dollars; set it to what the machine really costs


def measured_cost_per_1000_pages(events: Sequence[AuditEvent], rate: float = COST_PER_CPU_HOUR) -> float | None:
    """US dollars per 1,000 pages over every ingest in the events (compute time at ``rate`` per hour), or None."""
    ingests = [e for e in events if e.action == "ingest"]
    pages = sum(int(e.detail.get("pages", 0)) for e in ingests)
    seconds = sum(float(e.detail.get("seconds", 0.0)) for e in ingests)
    return seconds / 3600 * rate / pages * 1000 if pages else None


def p95(values: Sequence[float]) -> float:
    """Nearest-rank 95th percentile."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


@dataclass(frozen=True, slots=True)
class OpsReport:
    """Usage numbers for a period: questions, answers by rung and gaps."""

    files_seen: int
    parse_failures: int
    pages: int
    freshness_days: float | None
    answered: int
    partial: int
    declined: int
    thumbs_up_rate: float | None
    cost_per_1000_pages: float | None
    p95_ms: float
    graph: dict[str, int]
    graph_problems: tuple[str, ...]
    duplicates: int
    super_nodes: int
    no_evidence: int
    questions_cost: float | None
    failures_by_type: dict[str, int]
    in_review: int
    documents: int

    @property
    def asked(self) -> int:
        """Return how many questions were asked."""
        return self.answered + self.partial + self.declined


class OpsMetrics:
    """Builds the usage report from the audit events."""

    def __init__(
        self, docs: DocReader, graph: GraphReader, integrity: GraphIntegrity, rate: float = COST_PER_CPU_HOUR
    ) -> None:
        """Create the operations metrics."""
        self._docs = docs
        self._graph = graph
        self._integrity = integrity
        self._rate = rate

    def report(self, events: Sequence[AuditEvent], now_iso: str) -> OpsReport:
        """Build the usage report from the audit events."""
        ingests = [e for e in events if e.action == "ingest"]
        asks = [e for e in events if e.action == "ask"]
        files = sum(int(e.detail.get("files", 0)) for e in ingests)
        failed = sum(int(e.detail.get("rejected", 0)) for e in ingests)
        pages = sum(int(e.detail.get("pages", 0)) for e in ingests)
        seconds = sum(float(e.detail.get("seconds", 0.0)) for e in ingests)
        rungs = Counter(str(e.detail.get("rung", "")) for e in asks)
        votes = Counter(str(e.detail.get("vote", "")) for e in events if e.action == "feedback")
        total_votes = votes["up"] + votes["down"]
        by_type: Counter[str] = Counter()
        for e in ingests:
            by_type.update({k: int(v) for k, v in dict(e.detail.get("rejected_types", {})).items()})
        build = self._graph.load()
        canonical = [e for e in build.entities if not e.merged_into]
        names = Counter((e.name.casefold(), e.label) for e in canonical)
        degree = Counter(f.source_id for f in build.facts) + Counter(f.target_id for f in build.facts)
        mentioned = {m.entity_id for m in build.mentions}
        fresh = None
        if ingests:
            fresh = (datetime.fromisoformat(now_iso) - datetime.fromisoformat(ingests[-1].at)).total_seconds() / 86400
        return OpsReport(
            files_seen=files,
            parse_failures=failed,
            pages=pages,
            freshness_days=round(fresh, 2) if fresh is not None else None,
            answered=rungs["ANSWER"] + rungs["WARNING"],
            partial=rungs["PARTIAL"],
            declined=rungs["DECLINE"],
            thumbs_up_rate=round(votes["up"] / total_votes, 2) if total_votes else None,
            cost_per_1000_pages=round(seconds / 3600 * self._rate / pages * 1000, 6) if pages else None,
            p95_ms=p95([float(e.detail.get("elapsed_ms", 0.0)) for e in asks]),
            graph=self._graph.counts(),
            graph_problems=tuple(self._integrity.problems()),
            duplicates=sum(n - 1 for n in names.values() if n > 1),
            super_nodes=sum(n > SUPER_NODE_FACTS for n in degree.values()),
            no_evidence=sum(e.id not in mentioned for e in canonical),
            questions_cost=round(seconds / 3600 * self._rate / len(asks), 8) if asks and seconds else None,
            failures_by_type=dict(by_type),
            in_review=sum(int(e.detail.get("review", 0)) + int(e.detail.get("rejected", 0)) for e in ingests[-1:]),
            documents=len(self._docs.documents()),
        )


def render_report(r: OpsReport) -> str:
    """Format the usage report as text."""

    def pct(n: int) -> str:
        return f"{n} ({n / r.asked:.0%})" if r.asked else "0"

    fresh = "never ingested" if r.freshness_days is None else f"{r.freshness_days} days since the last ingest"
    thumbs = "no votes yet" if r.thumbs_up_rate is None else f"{r.thumbs_up_rate:.0%}"
    cost = "no ingest yet" if r.cost_per_1000_pages is None else f"${r.cost_per_1000_pages:.6f}"
    by_type = ", ".join(f"{k or 'no extension'} {n}" for k, n in sorted(r.failures_by_type.items())) or "none"
    per_question = "no questions yet" if r.questions_cost is None else f"${r.questions_cost:.8f}"
    graph = ", ".join(f"{k} {v}" for k, v in r.graph.items()) or "empty"
    return "\n".join(
        [
            "Operations metrics",
            "",
            f"  documents stored        {r.documents}",
            f"  parse failures          {r.parse_failures} of {r.files_seen} files read",
            f"    by file type          {by_type}",
            f"  files in review         {r.in_review} (from the last ingest)",
            f"  freshness               {fresh}",
            f"  questions               {r.asked}",
            f"    answered              {pct(r.answered)}",
            f"    partial               {pct(r.partial)}",
            f"    declined              {pct(r.declined)}",
            f"  thumbs-up rate          {thumbs}",
            f"  p95 answer time         {r.p95_ms:.1f} ms",
            f"  cost per 1,000 pages    {cost} (compute time at an assumed ${COST_PER_CPU_HOUR:.2f} per hour)",
            f"  cost per question       {per_question} (ingest compute spread over the questions asked)",
            f"  graph health            {graph}",
            f"    duplicate-looking     {r.duplicates}",
            f"    super nodes           {r.super_nodes} (more than {SUPER_NODE_FACTS} facts)",
            f"    no evidence           {r.no_evidence} entities with no mention",
            *(f"    problem: {p}" for p in r.graph_problems),
        ]
    )
