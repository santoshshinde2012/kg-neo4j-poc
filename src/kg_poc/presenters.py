"""Plain-text views of reports and releases for the CLI."""

from __future__ import annotations

import json
import textwrap
from collections.abc import Sequence

from kg_poc.domain.health import HealthItem, is_ready
from kg_poc.domain.model import IngestReport
from kg_poc.domain.release import ReleaseEvent, ReleaseRecord
from kg_poc.domain.trace import QueryTrace
from kg_poc.release.manager import CandidateResult


def ingest_report(report: IngestReport) -> str:
    """Format the ingest report."""
    lines = [f"documents read: {len(report.documents_read)} {list(report.documents_read)}"]
    for doc, reader in sorted(report.readers_used.items()):
        lines.append(f"  reader {reader:<15} {doc}")
    lines.append(f"unsupported (reported, not extracted): {len(report.unsupported)}")
    lines.extend(f"  - {u.doc_version_id} ({u.path}): {u.reason}" for u in report.unsupported)
    lines.append(f"held for review (not published to the graph): {len(report.held_for_review)}")
    for h in report.held_for_review:
        lines.append(f"  - {h.evidence.short()} [{h.summary}]: {'; '.join(h.reasons)}")
    lines.append(f"warnings: {len(report.warnings)}")
    lines.extend(f"  - {w}" for w in report.warnings)
    return "\n".join(lines)


def candidate(result: CandidateResult) -> str:
    """Format a release candidate result."""
    m = result.manifest
    lines = [
        f"release {m.release_id}  dataset={m.dataset}  schema={m.schema_version}",
        f"  graph artifact   {m.graph_artifact}",
        f"  passage artifact {m.passage_artifact}",
        f"  documents        {', '.join(f'{k} sha256:{v[:12]}' for k, v in sorted(m.documents.items()))}",
        f"  counts           {m.counts}",
        "  validation:",
    ]
    for r in result.validation.results:
        mark = "PASS" if r.passed else ("FAIL" if r.blocking else "WARN")
        lines.append(f"    [{mark}] {r.name:<21} {r.detail}")
    if result.activated:
        lines.append(f"  activated: readers now use {m.release_id} (previous: {result.previous or 'none'})")
    elif result.validation.passed:
        lines.append(f"  validated: {m.release_id} is ready; readers still use the current release")
    else:
        lines.append(f"  NOT activated: {m.release_id} failed validation; readers still use the current release")
    return "\n".join(lines)


def releases(records: Sequence[ReleaseRecord]) -> str:
    """Format the release list."""
    if not records:
        return "no releases"
    rows = [f"{'release':<8} {'status':<10} {'created_at':<26} dataset"]
    rows += [
        f"{r.manifest.release_id:<8} {r.status.value:<10} {r.manifest.created_at:<26} {r.manifest.dataset}"
        for r in records
    ]
    return "\n".join(rows)


def history(events: Sequence[ReleaseEvent]) -> str:
    """Format the release history."""
    return "\n".join(f"{e.at}  {e.action:<17} {e.release_id}  {e.detail}" for e in events) or "no events"


def health(items: Sequence[HealthItem]) -> str:
    """Format the health items."""
    lines = [f"{'[OK]' if i.ok else '[FAIL]':<6} {i.name:<15} {i.detail}" for i in items]
    lines.append("ready" if is_ready(items) else "NOT ready")
    return "\n".join(lines)


def query_trace(trace: QueryTrace) -> str:
    """Every query the question ran against Neo4j: the statement, its parameters and the rows it returned."""
    blocks = [f"Neo4j queries run for this question: {len(trace.queries)}"]
    for number, q in enumerate(trace.queries, start=1):
        lines = ["", f"[{number}]", textwrap.dedent(q.statement).strip()]
        lines.append(f"parameters: {json.dumps(q.parameters, ensure_ascii=False)}")
        lines.append(f"rows: {len(q.rows)}")
        lines.extend(f"  {json.dumps(row, ensure_ascii=False)}" for row in q.rows)
        blocks.append("\n".join(lines))
    return "\n".join(blocks)
