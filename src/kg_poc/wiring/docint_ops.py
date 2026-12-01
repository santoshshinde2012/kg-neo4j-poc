"""Wiring for operating the corpus: audit, gaps, regression, re-ingest and metrics."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from kg_poc.config import Settings
from kg_poc.docint.ops.acl_refresh import AclRefresher
from kg_poc.docint.ops.audit import Auditor, InMemoryAuditSink, JsonlAuditSink
from kg_poc.docint.ops.canary import CanaryRunner
from kg_poc.docint.ops.deletion import DeletionService
from kg_poc.docint.ops.feedback import FeedbackService
from kg_poc.docint.ops.gaps import GapLog, InMemoryGapLog, JsonlGapLog
from kg_poc.docint.ops.ingest import IngestService
from kg_poc.docint.ops.metrics import COST_PER_CPU_HOUR, OpsMetrics
from kg_poc.docint.ops.regression import InMemoryLastGood, JsonLastGood, LastGoodStore
from kg_poc.docint.ops.reingest import Refresh, ReingestService
from kg_poc.docint.ops.spend import AuditedCostRate, FilePageCounter, SpendGuard
from kg_poc.docint.pipeline import DocIntPipeline
from kg_poc.docint.ports import DocStore
from kg_poc.docint.qa.evaluation import Asker
from kg_poc.docint.search import report as search_report
from kg_poc.ports import (
    Clock,
)
from kg_poc.wiring.docint_graph import GraphServices
from kg_poc.wiring.docint_ingest import source_acl
from kg_poc.wiring.docint_search import SearchServices


@dataclass
class OpsServices:
    """Running it: the audit trail, the gap log, feedback, metrics, canary questions, deletes, the last good run."""

    auditor: Auditor
    gaps: GapLog
    feedback: FeedbackService
    metrics: OpsMetrics
    canary: CanaryRunner
    deletion: DeletionService
    last_good: LastGoodStore
    clock: Clock
    reingest: ReingestService
    ingest: IngestService
    evaluator: Asker  # answers golden questions without writing to the audit trail or the gap log
    acl: AclRefresher  # re-reads the source's access rules and updates the stored ones


def build_ops_sinks(settings: Settings, clock: Clock) -> tuple[Auditor, GapLog, LastGoodStore]:
    """Files under the state folder when the data lives in Neo4j; memory otherwise, so tests leave nothing behind."""
    if settings.backend == "memory":
        return Auditor(InMemoryAuditSink(), clock), InMemoryGapLog(), InMemoryLastGood()
    folder = settings.state_dir / "ops"
    return (
        Auditor(JsonlAuditSink(folder / "audit.jsonl"), clock),
        JsonlGapLog(folder / "gaps.jsonl"),
        JsonLastGood(folder / "last-good.json"),
    )


def refresh_steps(graph: GraphServices, search: SearchServices) -> list[Refresh]:
    """What is rebuilt on top of the corpus after it changes: the entity graph, its communities, the search index."""

    def rebuild_graph() -> str:
        graph.writer.ensure_schema()
        counts = graph.service.build().counts()
        return f"entity graph rebuilt: {counts['Entity']} entities, {counts['Fact']} facts"

    def refresh_communities() -> str:
        return f"communities rebuilt: {len(graph.communities.refresh())}"

    def reindex() -> str:
        return "search index: " + search_report.index_summary(search.indexer.index_all())

    return [rebuild_graph, refresh_communities, reindex]


def build_ops_services(
    clock: Clock,
    parts: tuple[Auditor, GapLog, LastGoodStore],
    docs: DocStore,
    graph: GraphServices,
    evaluator: Asker,
    *,
    pipeline: DocIntPipeline,
    search: SearchServices,
    spend_cap: float | None = None,
    resolves: Callable[[str], bool] | None = None,
) -> OpsServices:
    """Connect the operations services."""
    auditor, gaps, last_good = parts
    spend = SpendGuard(spend_cap, FilePageCounter(), AuditedCostRate(auditor.events, COST_PER_CPU_HOUR))
    deletion = DeletionService(docs, graph.reader, graph.integrity, auditor, graph.communities)
    return OpsServices(
        auditor,
        gaps,
        FeedbackService(auditor, gaps, clock),
        OpsMetrics(docs, graph.reader, graph.integrity),
        CanaryRunner(evaluator, auditor),
        deletion,
        last_good,
        clock,
        ReingestService(docs, pipeline, auditor, refresh_steps(graph, search), remove=deletion.delete, spend=spend),
        IngestService(pipeline, docs, auditor, spend, resolves),
        evaluator,
        AclRefresher(docs, docs, source_acl(), auditor, resolves),
    )
