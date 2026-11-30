"""The 'docs' commands for running the system: audit, gaps, feedback, metrics, quality, canary, compare, delete."""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.model import CorpusBuild
from kg_poc.docint.ops import canary as canary_report
from kg_poc.docint.ops import quality as quality_report
from kg_poc.docint.ops import regression
from kg_poc.docint.ops.gaps import weekly_review
from kg_poc.docint.ops.metrics import render_report
from kg_poc.docint.ops.reingest import render_plan
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.wiring.docint import DocIntServices
from kg_poc.wiring.docint_ops import OpsServices

OPS_ACTIONS = (
    "audit",
    "gaps",
    "gap-close",
    "report",
    "feedback",
    "metrics",
    "quality",
    "canary",
    "compare",
    "delete",
    "reingest",
)


def add_ops_parser(ds: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    """Add the operations commands to the `docs` parser."""
    audit = ds.add_parser("audit", help="the audit trail: who asked, ingested, deleted or decided, and when")
    audit.add_argument("--action", help="show one kind of event (ask, ingest, delete, feedback, report, canary)")
    gaps = ds.add_parser("gaps", help="questions the system could not answer, with the reason; the weekly review")
    gaps.add_argument("--days", type=int, default=7)
    gaps.add_argument("--all", action="store_true", help="include closed entries")
    close = ds.add_parser(
        "gap-close", help="close a gap entry once the missing document was added or the question fixed"
    )
    close.add_argument("gap_id")
    report = ds.add_parser("report", help="one tap: tell the system an answer was wrong or missing")
    report.add_argument("answer_id")
    report.add_argument("note", nargs="?", default="reported by a person")
    feedback = ds.add_parser("feedback", help="a thumb on an answer (a thumbs down also opens a gap entry)")
    feedback.add_argument("answer_id")
    feedback.add_argument("vote", choices=("up", "down"))
    ds.add_parser(
        "metrics", help="parse failures, freshness, answer shares, thumbs, cost per 1,000 pages, p95, graph health"
    )
    quality = ds.add_parser("quality", help="faithfulness, context precision, context recall and answer relevance")
    quality.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    canary = ds.add_parser("canary", help="ask the canary questions; exits 1 when one fails")
    canary.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    compare = ds.add_parser(
        "compare", help="run the golden set and compare with the last good run; exits 1 on a regression"
    )
    compare.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    compare.add_argument(
        "--accept", action="store_true", help="save this run as the last good run when nothing regressed"
    )
    reingest = ds.add_parser(
        "reingest", help="read only new or changed files, then rebuild the graph, communities and search index"
    )
    reingest.add_argument("folder", nargs="?", help="the corpus folder (default: data/docint/corpus)")
    reingest.add_argument("--dry-run", action="store_true", help="show what would be read and change nothing")
    reingest.add_argument("--prune", action="store_true", help="also delete stored documents whose file is gone")
    delete = ds.add_parser("delete", help="delete one document and everything only it supported")
    delete.add_argument("doc_id")
    delete.add_argument("--by", default="user", help="who is deleting, for the audit trail")


def record_ingest(services: DocIntServices, build: CorpusBuild, seconds: float, files: int) -> None:
    """Record an ingest in the audit trail and the metrics."""
    pages = sum(max((c.page for c in build.chunks if c.doc_id == d.id), default=1) for d in build.documents)
    services.ops.auditor.log(
        "ingest",
        "corpus",
        files=files,
        documents=len(build.documents),
        rejected=len(build.rejected),
        rejected_types=dict(Counter(Path(r.path).suffix.lower() for r in build.rejected)),
        review=len(build.review),
        pages=pages,
        seconds=round(seconds, 3),
    )


class Stopwatch:
    """Timer that reports the seconds since it started."""

    def __init__(self) -> None:
        """Create the stopwatch."""
        self._start = time.perf_counter()

    def seconds(self) -> float:
        """Return the seconds since the stopwatch started."""
        return time.perf_counter() - self._start


def run_ops(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Run an operations subcommand and return the exit code."""
    ops = services.ops
    path = Path(getattr(args, "questions", None) or data_dir / "docint" / "gold" / "answers.json")
    match args.docs_action:
        case "audit":
            events = ops.auditor.events(args.action)
            print(f"audit trail: {len(events)} events")
            for e in events:
                print(f"  {e.at}  {e.actor:<8} {e.action:<9} {e.subject}  {json.dumps(e.detail, sort_keys=True)}")
        case "gaps":
            entries = ops.gaps.entries()
            print(
                weekly_review(
                    entries if args.all else [e for e in entries if e.status == "open"], ops.clock.now_iso(), args.days
                )
            )
        case "gap-close":
            if not ops.gaps.close(args.gap_id):
                raise ValueError(f"no open gap '{args.gap_id}' (see ./run.sh docs gaps)")
            ops.auditor.log("gap-close", args.gap_id)
            print(f"closed {args.gap_id}")
        case "report" | "feedback":
            print(_feedback(args, ops))
        case "metrics":
            print(render_report(ops.metrics.report(ops.auditor.events(), ops.clock.now_iso())))
        case "quality":
            print(quality_report.render(quality_report.measure(qa_eval.run(ops.evaluator, qa_eval.load(path)))))
        case "canary":
            results = ops.canary.run(qa_eval.load(path))
            print(canary_report.render(results))
            return 0 if results and all(r.passed for r in results) else 1
        case "compare":
            return _compare(args, services, path)
        case "reingest":
            return _reingest(args, services, data_dir)
        case "delete":
            done = ops.deletion.delete(args.doc_id, actor=args.by)
            removed = ", ".join(f"{k} {n}" for k, n in done.removed.items()) or "nothing else"
            print(f"deleted {done.doc_id}; removed: {removed}")
    return 0


def _compare(args: argparse.Namespace, services: DocIntServices, path: Path) -> int:
    """Handle `docs compare`: compare answers with the last good run."""
    ops = services.ops
    now = regression.snapshot(qa_eval.run(ops.evaluator, qa_eval.load(path)))
    result = regression.compare(ops.last_good.load(), now)
    print(regression.render(result))
    if result.regressions:
        return 1
    if args.accept or result.baseline:
        ops.last_good.save(now)
        ops.auditor.log("accept", "last-good", questions=len(now))
        print(f"saved as the last good run ({len(now)} questions)")
    return 0


def _reingest(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Handle `docs reingest`: read only what changed."""
    folder = Path(args.folder) if args.folder else data_dir / "docint" / "corpus"
    if not folder.is_dir():
        raise ValueError(f"'{folder}' is not a folder")
    service = services.ops.reingest
    entries = entries_from_folder(folder)
    services.store.ensure_schema()
    if args.dry_run:
        print(render_plan(service.plan(entries), dry_run=True))
        return 0
    result = service.run(entries, prune=args.prune)
    print(render_plan(result.plan, dry_run=False))
    if result.build is not None:
        print(f"stored: {len(result.build.documents)} document(s), {len(result.build.rejected)} sent to review")
    print("\n".join(f"  removed {i}" for i in result.removed))
    print("\n".join(f"  {line}" for line in result.refreshed) or "  nothing changed, nothing rebuilt")
    return 0


def _feedback(args: argparse.Namespace, ops: OpsServices) -> str:
    """Handle `docs feedback`: record a thumbs up or down."""
    if args.docs_action == "report":
        entry = ops.feedback.report(args.answer_id, args.note)
        return f"thank you: {entry.id} is in the gap log ({entry.reason.value})"
    ops.feedback.thumb(args.answer_id, args.vote == "up")
    return f"recorded a thumbs {args.vote} for {args.answer_id}"
