"""Command line interface. Parses arguments, asks the composition root for an App, prints results.

Each command group lives in its own module (``cli.release``, ``cli.docs``, ``cli.ops``) and registers its parser and
its runner here; ``_run`` looks the runner up by command name instead of branching on it.
"""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable, Sequence
from dataclasses import replace

from kg_poc import presenters
from kg_poc.answering.composer import answer_to_json
from kg_poc.cli.args import (
    MAX_CONTEXT_CHARS,
    MAX_QUESTION_CHARS,
    dataset_name_arg,
    dataset_path,
    release_id_arg,
    text_arg,
)
from kg_poc.cli.auth import add_auth_parser, run_auth
from kg_poc.cli.docs import add_docs_parser, run_docs
from kg_poc.cli.failure import report_failure
from kg_poc.cli.release import add_health_parser, add_release_parser, run_health, run_release
from kg_poc.cli.requester import attach_sign_in
from kg_poc.cli.serve import add_serve_parser, run_serve
from kg_poc.composition import App, build_app
from kg_poc.config import LOG_LEVELS, Settings
from kg_poc.demo import run_demo
from kg_poc.domain.questions import UseContext
from kg_poc.domain.trace import QueryTrace
from kg_poc.logging_config import configure_logging
from kg_poc.wiring.auth import signed_in_requester
from kg_poc.wiring.v1 import build_pipeline

log = logging.getLogger(__name__)

Runner = Callable[[argparse.Namespace, App], int]


def _parser() -> argparse.ArgumentParser:
    """Build the top-level argument parser with every command group."""
    p = argparse.ArgumentParser(
        prog="kgpoc", description="Graph Plus Documents: cited answers from a graph and passages"
    )
    p.add_argument("--offline", action="store_true", help="use in-memory stores (no Neo4j); state lasts one command")
    p.add_argument("--log-level", choices=LOG_LEVELS, help="stderr log level (default: KG_LOG_LEVEL or WARNING)")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("schema", help="create constraints and indexes")
    sub.add_parser("reset", help="delete every POC node and file-store passage (dedicated POC database only)")
    seed = sub.add_parser("seed", help="build, validate and activate a dataset (default: v1)")
    seed.add_argument("dataset", nargs="?", default="v1", type=dataset_name_arg)
    rep = sub.add_parser("ingest-report", help="dry run: read a dataset and show what would be published or held")
    rep.add_argument("dataset", nargs="?", default="v1", type=dataset_name_arg)

    ask = sub.add_parser("ask", help="ask a question against the active (or a pinned) release")
    ask.add_argument("question", type=text_arg(MAX_QUESTION_CHARS, "the question"))
    ask.add_argument("--region", type=text_arg(MAX_CONTEXT_CHARS, "--region"), help="for example EU")
    ask.add_argument("--accessory", type=text_arg(MAX_CONTEXT_CHARS, "--accessory"), help='for example "Wire rack"')
    ask.add_argument("--cook-time", dest="cook_time", type=text_arg(MAX_CONTEXT_CHARS, "--cook-time"))
    ask.add_argument("--release", type=release_id_arg, help="pin a specific release id (for inspection)")
    ask.add_argument("--json", action="store_true")
    ask.add_argument("--trace", action="store_true", help="also print every Neo4j query the question ran (needs Neo4j)")

    add_release_parser(sub)
    add_health_parser(sub)
    add_docs_parser(sub)
    add_auth_parser(sub)
    add_serve_parser(sub)

    sub.add_parser("demo", help="reset, seed v1, ask the sample questions, then exercise the release protocol")
    return p


def _schema(_args: argparse.Namespace, app: App) -> int:
    """Create the constraints and indexes."""
    app.releases.ensure_schema()
    print("constraints and indexes are in place")
    return 0


def _reset(_args: argparse.Namespace, app: App) -> int:
    """Delete all data in the database."""
    app.reset()
    print("POC data removed")
    return 0


def _seed(args: argparse.Namespace, app: App) -> int:
    """Build and publish the sample release."""
    app.releases.ensure_schema()
    result = app.releases.publish(dataset_path(app.settings, args.dataset))
    print(presenters.ingest_report(result.build.report))
    print(presenters.candidate(result))
    return 0 if result.activated else 1


def _ingest_report(args: argparse.Namespace, app: App) -> int:
    """Print the ingest report for a dataset."""
    print(presenters.ingest_report(build_pipeline().build(dataset_path(app.settings, args.dataset)).report))
    return 0


def _ask(args: argparse.Namespace, app: App, trace: QueryTrace | None = None) -> int:
    """Answer one question and print the result."""
    ctx = UseContext(args.region, args.accessory, args.cook_time)
    answer = app.answerer.answer(args.question, ctx, args.release)
    print(answer_to_json(answer) if args.json else app.composer.render(answer))
    if trace is not None:
        print("\n" + presenters.query_trace(trace))
    return 0


def _demo(_args: argparse.Namespace, app: App) -> int:
    """Run the guided demo."""
    return run_demo(app, app.settings.data_dir / "datasets")


RUNNERS: dict[str, Runner] = {
    "schema": _schema,
    "reset": _reset,
    "seed": _seed,
    "ingest-report": _ingest_report,
    "release": run_release,
    "health": run_health,
    "demo": _demo,
    "docs": run_docs,
    "serve": run_serve,
}


def _run(args: argparse.Namespace, app: App, trace: QueryTrace | None = None) -> int:
    """Dispatch the parsed command to its handler."""
    if args.command == "ask":
        return _ask(args, app, trace)
    return RUNNERS[args.command](args, app)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    args = _parser().parse_args(argv)
    uri = ""
    try:
        settings = Settings.from_env()
        uri = settings.neo4j_uri
        if args.offline:
            settings = replace(settings, backend="memory", passage_store="memory-keyword")
        configure_logging(args.log_level or settings.log_level, settings.log_format)
        if args.command == "auth":
            return run_auth(args, settings)
        signed_in_settings = settings
        attach_sign_in(args, settings.auth_mode, lambda: signed_in_requester(signed_in_settings))
        trace = QueryTrace() if getattr(args, "trace", False) else None
        if trace is not None and settings.backend != "neo4j":
            raise ValueError("--trace shows Neo4j queries, so it cannot be used with --offline")
        with build_app(settings, trace=trace) as app:
            return _run(args, app, trace)
    except (KeyboardInterrupt, Exception) as exc:  # noqa: BLE001 - every failure becomes one line and an exit status
        return report_failure(exc, uri)
