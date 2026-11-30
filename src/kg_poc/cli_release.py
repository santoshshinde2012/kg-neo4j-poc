"""The ``release`` and ``health`` commands."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from kg_poc import presenters
from kg_poc.cli_args import dataset_name_arg, dataset_path, release_id_arg
from kg_poc.composition import App
from kg_poc.domain.health import is_ready
from kg_poc.release.faults import parse_fault


def add_release_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the `release` command group to the parser."""
    rel = sub.add_parser("release", help="candidate, validate, switch, rollback")
    rs = rel.add_subparsers(dest="action", required=True)
    b = rs.add_parser("build", help="build and validate a candidate beside the live release")
    b.add_argument("dataset", type=dataset_name_arg)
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
    sw.add_argument("release_id", type=release_id_arg)
    rs.add_parser("rollback")
    d = rs.add_parser("discard")
    d.add_argument("release_id", type=release_id_arg)


def add_health_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the `health` command to the parser."""
    health = sub.add_parser("health", help="readiness: server, database, schema, active release (exit 1 if not ready)")
    health.add_argument("--json", action="store_true")


def run_health(args: argparse.Namespace, app: App) -> int:
    """Run the health checks and return the exit code."""
    items = app.health.check()
    if args.json:
        print(json.dumps({"ready": is_ready(items), "checks": [asdict(i) for i in items]}, indent=2))
    else:
        print(presenters.health(items))
    return 0 if is_ready(items) else 1


def run_release(args: argparse.Namespace, app: App) -> int:
    """Run a `release` subcommand and return the exit code."""
    match args.action:
        case "build":
            faults = [parse_fault(f) for f in args.fault]
            dataset = dataset_path(app.settings, args.dataset)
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
