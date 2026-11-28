"""Command line interface. Parses arguments, asks the composition root for an App, prints results."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from neo4j.exceptions import AuthError, ServiceUnavailable

from kg_poc import presenters
from kg_poc.answering.composer import answer_to_json
from kg_poc.composition import App, build_app, build_pipeline
from kg_poc.config import Settings
from kg_poc.demo import run_demo
from kg_poc.domain.questions import UseContext
from kg_poc.release.faults import parse_fault
from kg_poc.release.manager import ReleaseError


def _dataset(settings: Settings, name: str) -> Path:
    path = Path(name)
    if not path.is_dir():
        path = settings.data_dir / "datasets" / name
    if not (path / "catalog.csv").is_file():
        raise SystemExit(f"error: dataset '{name}' not found (looked for {path}/catalog.csv)")
    return path


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kgpoc", description="Graph plus documents for appliance-manual questions.")
    p.add_argument("--offline", action="store_true", help="use in-memory stores (no Neo4j); state lasts one command")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("schema", help="create constraints and indexes")
    sub.add_parser("reset", help="delete every POC node and file-store passage (dedicated POC database only)")
    seed = sub.add_parser("seed", help="build, validate and activate a dataset (default: v1)")
    seed.add_argument("dataset", nargs="?", default="v1")
    rep = sub.add_parser("ingest-report", help="dry run: read a dataset and show what would be published or held")
    rep.add_argument("dataset", nargs="?", default="v1")

    ask = sub.add_parser("ask", help="ask a question against the active (or a pinned) release")
    ask.add_argument("question")
    ask.add_argument("--region", help="for example EU")
    ask.add_argument("--accessory", help='for example "Wire rack"')
    ask.add_argument("--cook-time", dest="cook_time")
    ask.add_argument("--release", help="pin a specific release id (for inspection)")
    ask.add_argument("--json", action="store_true")

    rel = sub.add_parser("release", help="candidate, validate, switch, rollback")
    rs = rel.add_subparsers(dest="action", required=True)
    b = rs.add_parser("build", help="build and validate a candidate beside the live release")
    b.add_argument("dataset")
    b.add_argument(
        "--fault",
        action="append",
        default=[],
        help="drop-passages:<DOC_ID> or stale-temperature:<APPLIANCE>:<TEMPERATURE>",
    )
    b.add_argument("--switch", action="store_true", help="activate it if validation passes")
    rs.add_parser("list")
    rs.add_parser("history")
    rs.add_parser("active")
    sw = rs.add_parser("switch")
    sw.add_argument("release_id")
    rs.add_parser("rollback")
    d = rs.add_parser("discard")
    d.add_argument("release_id")

    sub.add_parser("demo", help="reset, seed v1, ask the sample questions, then exercise the release protocol")
    return p


def _run(args: argparse.Namespace, app: App) -> int:
    s = app.settings
    match args.command:
        case "schema":
            app.releases.ensure_schema()
            print("constraints and indexes are in place")
        case "reset":
            app.reset()
            print("POC data removed")
        case "seed":
            app.releases.ensure_schema()
            result = app.releases.publish(_dataset(s, args.dataset))
            print(presenters.ingest_report(result.build.report))
            print(presenters.candidate(result))
            return 0 if result.activated else 1
        case "ingest-report":
            print(presenters.ingest_report(build_pipeline().build(_dataset(s, args.dataset)).report))
        case "ask":
            ctx = UseContext(args.region, args.accessory, args.cook_time)
            answer = app.answerer.answer(args.question, ctx, args.release)
            print(answer_to_json(answer) if args.json else app.composer.render(answer))
        case "release":
            return _release(args, app)
        case "demo":
            return run_demo(app, s.data_dir / "datasets")
    return 0


def _release(args: argparse.Namespace, app: App) -> int:
    match args.action:
        case "build":
            faults = [parse_fault(f) for f in args.fault]
            dataset = _dataset(app.settings, args.dataset)
            result = (
                app.releases.publish(dataset, faults) if args.switch else app.releases.build_candidate(dataset, faults)
            )
            print(presenters.candidate(result))
            return 0 if result.validation.passed else 1
        case "list":
            print(presenters.releases(app.registry.list_releases()))
        case "history":
            print(presenters.history(app.registry.history()))
        case "active":
            record = app.registry.active()
            print(presenters.releases([record]) if record else "no active release")
        case "switch":
            previous = app.releases.switch(args.release_id)
            print(f"active release: {args.release_id} (previous: {previous or 'none'})")
        case "rollback":
            target, previous = app.releases.rollback()
            print(f"rolled back: active release {target} (was {previous})")
        case "discard":
            app.releases.discard(args.release_id)
            print(f"discarded artifacts of {args.release_id}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = Settings.from_env()
    if args.offline:
        settings = Settings(
            backend="memory", passage_store="memory-keyword", data_dir=settings.data_dir, state_dir=settings.state_dir
        )
    try:
        with build_app(settings) as app:
            return _run(args, app)
    except (ServiceUnavailable, AuthError) as exc:
        print(
            f"error: cannot reach Neo4j at {settings.neo4j_uri} ({exc.__class__.__name__}). "
            "Run ./run.sh up, or use --offline.",
            file=sys.stderr,
        )
        return 2
    except (ReleaseError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
