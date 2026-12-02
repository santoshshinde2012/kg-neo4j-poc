"""The 'docs' commands for running the system: audit, gaps, feedback, metrics, quality, canary, compare, delete."""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path

from kg_poc.cli.requester import add_requester_arguments, requester_from
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.ops import acl_refresh, regression
from kg_poc.docint.ops import canary as canary_report
from kg_poc.docint.ops import quality as quality_report
from kg_poc.docint.ops.gaps import weekly_review
from kg_poc.docint.ops.metrics import render_report
from kg_poc.docint.ops.reingest import render_plan
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.wiring.docint import DocIntServices


def add_ops_parser(ds: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    """Add the operations commands to the `docs` parser."""
    audit = ds.add_parser("audit", help="the audit trail: who asked, ingested, deleted or decided, and when")
    audit.add_argument(
        "--action", help="show one kind of event (ask, ingest, delete, feedback, report, canary, access_denied)"
    )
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
    add_requester_arguments(quality)
    canary = ds.add_parser("canary", help="ask the canary questions; exits 1 when one fails")
    canary.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    add_requester_arguments(canary)
    compare = ds.add_parser(
        "compare", help="run the golden set and compare with the last good run; exits 1 on a regression"
    )
    compare.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    add_requester_arguments(compare)
    compare.add_argument(
        "--accept", action="store_true", help="save this run as the last good run when nothing regressed"
    )
    reingest = ds.add_parser(
        "reingest", help="read only new or changed files, then rebuild the graph, communities and search index"
    )
    reingest.add_argument("folder", nargs="?", help="the corpus folder (default: data/docint/corpus)")
    reingest.add_argument("--dry-run", action="store_true", help="show what would be read and change nothing")
    reingest.add_argument("--prune", action="store_true", help="also delete stored documents whose file is gone")
    acl = ds.add_parser(
        "acl-refresh", help="read the access rules from the source again and update the stored ones (no re-read)"
    )
    acl.add_argument("folder", nargs="?", help="the corpus folder (default: data/docint/corpus)")
    acl.add_argument("--dry-run", action="store_true", help="show what would change and change nothing")
    acl.add_argument(
        "--check",
        action="store_true",
        help="change nothing; exit with status 1 when the stored rules differ from the source (for schedules)",
    )
    acl.add_argument("--by", default="operator", help="who is running the refresh, for the audit trail")
    delete = ds.add_parser("delete", help="delete one document and everything only it supported")
    delete.add_argument("doc_id")
    delete.add_argument("--by", default="user", help="who is deleting, for the audit trail")


def _gold_path(args: argparse.Namespace, data_dir: Path) -> Path:
    """The golden-questions file named on the command line, or the default one."""
    return Path(getattr(args, "questions", None) or data_dir / "docint" / "gold" / "answers.json")


def _audit(args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs audit`: print the audit trail."""
    events = services.ops.auditor.events(args.action)
    print(f"audit trail: {len(events)} events")
    for e in events:
        print(f"  {e.at}  {e.actor:<8} {e.action:<9} {e.subject}  {json.dumps(e.detail, sort_keys=True)}")
    return 0


def _gaps(args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs gaps`: the weekly review of unanswered questions."""
    ops = services.ops
    entries = ops.gaps.entries()
    shown = entries if args.all else [e for e in entries if e.status == "open"]
    print(weekly_review(shown, ops.clock.now_iso(), args.days))
    return 0


def _gap_close(args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs gap-close`."""
    ops = services.ops
    if not ops.gaps.close(args.gap_id):
        raise ValueError(f"no open gap '{args.gap_id}' (see ./run.sh docs gaps)")
    ops.auditor.log("gap-close", args.gap_id)
    print(f"closed {args.gap_id}")
    return 0


def _report(args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs report`: tell the system an answer was wrong or missing."""
    entry = services.ops.feedback.report(args.answer_id, args.note)
    print(f"thank you: {entry.id} is in the gap log ({entry.reason.value})")
    return 0


def _feedback(args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs feedback`: record a thumbs up or down."""
    services.ops.feedback.thumb(args.answer_id, args.vote == "up")
    print(f"recorded a thumbs {args.vote} for {args.answer_id}")
    return 0


def _metrics(_args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs metrics`."""
    ops = services.ops
    print(render_report(ops.metrics.report(ops.auditor.events(), ops.clock.now_iso())))
    return 0


def _quality(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Handle `docs quality`: faithfulness, context precision and recall, answer relevance."""
    results = qa_eval.run(services.ops.evaluator, qa_eval.load(_gold_path(args, data_dir)), requester_from(args))
    print(quality_report.render(quality_report.measure(results)))
    return 0


def _canary(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Handle `docs canary`: ask the canary questions; 1 when one fails."""
    results = services.ops.canary.run(qa_eval.load(_gold_path(args, data_dir)), requester_from(args))
    print(canary_report.render(results))
    return 0 if results and all(r.passed for r in results) else 1


def _compare_command(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Handle `docs compare`."""
    return _compare(args, services, _gold_path(args, data_dir))


def _acl_refresh(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Handle `docs acl-refresh`: apply the source's current access rules to the stored documents."""
    folder = Path(args.folder) if args.folder else data_dir / "docint" / "corpus"
    if not folder.is_dir():
        raise ValueError(f"no folder {folder}")
    check = bool(getattr(args, "check", False))
    result = services.ops.acl.refresh(folder, dry_run=args.dry_run or check, actor=args.by)
    print(acl_refresh.render(result))
    if not check:
        return 0
    if result.changes:
        count = len(result.changes)
        print(f"drift: {count} stored document(s) differ from the source; run ./run.sh docs acl-refresh {folder}")
        return 1
    print("in sync: the stored access rules match the source")
    return 0


def _delete(args: argparse.Namespace, services: DocIntServices, _data_dir: Path) -> int:
    """Handle `docs delete`: delete one document and everything only it supported."""
    done = services.ops.deletion.delete(args.doc_id, actor=args.by)
    removed = ", ".join(f"{k} {n}" for k, n in done.removed.items()) or "nothing else"
    print(f"deleted {done.doc_id}; removed: {removed}")
    return 0


OpsHandler = Callable[[argparse.Namespace, DocIntServices, Path], int]


def _compare(args: argparse.Namespace, services: DocIntServices, path: Path) -> int:
    """Handle `docs compare`: compare answers with the last good run."""
    ops = services.ops
    now = regression.snapshot(qa_eval.run(ops.evaluator, qa_eval.load(path), requester_from(args)))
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


OPS_HANDLERS: dict[str, OpsHandler] = {
    "audit": _audit,
    "gaps": _gaps,
    "gap-close": _gap_close,
    "report": _report,
    "feedback": _feedback,
    "metrics": _metrics,
    "quality": _quality,
    "canary": _canary,
    "compare": _compare_command,
    "delete": _delete,
    "acl-refresh": _acl_refresh,
    "reingest": _reingest,
}
OPS_ACTIONS = tuple(OPS_HANDLERS)
