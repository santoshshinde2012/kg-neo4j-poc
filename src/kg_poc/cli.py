"""Command line interface. Parses arguments, asks the composition root for an App, prints results."""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path

from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable

from kg_poc import presenters
from kg_poc.answering.composer import answer_to_json
from kg_poc.cli_ops import OPS_ACTIONS, Stopwatch, add_ops_parser, record_ingest, run_ops
from kg_poc.composition import App, DocIntServices, GraphServices, build_app, build_pipeline
from kg_poc.config import LOG_LEVELS, ConfigError, Settings
from kg_poc.demo import run_demo
from kg_poc.docint import report as docint_report
from kg_poc.docint.graph import report as graph_report
from kg_poc.docint.graph.evaluation import evaluate, load_gold
from kg_poc.docint.graph.evaluation import render as render_evaluation
from kg_poc.docint.pipeline import entries_from_folder
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.docint.qa import render as qa_render
from kg_poc.docint.search import report as search_report
from kg_poc.docint.search.evaluation import compare_context, load_questions
from kg_poc.docint.search.evaluation import render as render_search_eval
from kg_poc.domain.health import is_ready
from kg_poc.domain.questions import UseContext
from kg_poc.domain.trace import QueryTrace
from kg_poc.logging_config import configure_logging
from kg_poc.release.faults import parse_fault
from kg_poc.release.manager import ReleaseError

log = logging.getLogger(__name__)

MAX_QUESTION_CHARS = 500
MAX_CONTEXT_CHARS = 100
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_RELEASE_ID = re.compile(r"^R\d{4,}$")


def _text(limit: int, label: str) -> Callable[[str], str]:
    def parse(value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise argparse.ArgumentTypeError(f"{label} must not be empty")
        if len(cleaned) > limit:
            raise argparse.ArgumentTypeError(f"{label} is {len(cleaned)} characters; the limit is {limit}")
        if any(ord(c) < 32 or ord(c) == 127 for c in cleaned):
            raise argparse.ArgumentTypeError(f"{label} must not contain control characters")
        return cleaned

    return parse


def _release_id(value: str) -> str:
    if not _RELEASE_ID.match(value):
        raise argparse.ArgumentTypeError(f"'{value}' is not a release id (expected R0001, R0002, ...)")
    return value


def _dataset_name(value: str) -> str:
    if not (_NAME.match(value) or Path(value).is_dir()):
        raise argparse.ArgumentTypeError(f"'{value}' is not a dataset name (letters, digits, - _ .) or a folder")
    return value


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
    p.add_argument("--log-level", choices=LOG_LEVELS, help="stderr log level (default: KG_LOG_LEVEL or WARNING)")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("schema", help="create constraints and indexes")
    sub.add_parser("reset", help="delete every POC node and file-store passage (dedicated POC database only)")
    seed = sub.add_parser("seed", help="build, validate and activate a dataset (default: v1)")
    seed.add_argument("dataset", nargs="?", default="v1", type=_dataset_name)
    rep = sub.add_parser("ingest-report", help="dry run: read a dataset and show what would be published or held")
    rep.add_argument("dataset", nargs="?", default="v1", type=_dataset_name)

    ask = sub.add_parser("ask", help="ask a question against the active (or a pinned) release")
    ask.add_argument("question", type=_text(MAX_QUESTION_CHARS, "the question"))
    ask.add_argument("--region", type=_text(MAX_CONTEXT_CHARS, "--region"), help="for example EU")
    ask.add_argument("--accessory", type=_text(MAX_CONTEXT_CHARS, "--accessory"), help='for example "Wire rack"')
    ask.add_argument("--cook-time", dest="cook_time", type=_text(MAX_CONTEXT_CHARS, "--cook-time"))
    ask.add_argument("--release", type=_release_id, help="pin a specific release id (for inspection)")
    ask.add_argument("--json", action="store_true")
    ask.add_argument("--trace", action="store_true", help="also print every Neo4j query the question ran (needs Neo4j)")

    rel = sub.add_parser("release", help="candidate, validate, switch, rollback")
    rs = rel.add_subparsers(dest="action", required=True)
    b = rs.add_parser("build", help="build and validate a candidate beside the live release")
    b.add_argument("dataset", type=_dataset_name)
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
    sw.add_argument("release_id", type=_release_id)
    rs.add_parser("rollback")
    d = rs.add_parser("discard")
    d.add_argument("release_id", type=_release_id)

    health = sub.add_parser("health", help="readiness: server, database, schema, active release (exit 1 if not ready)")
    health.add_argument("--json", action="store_true")

    _add_docs_parser(sub)

    sub.add_parser("demo", help="reset, seed v1, ask the sample questions, then exercise the release protocol")
    return p


def _add_docs_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    docs = sub.add_parser(
        "docs", help="the article-shaped corpus: contracts, vendors and policies as sections and chunks"
    )
    ds = docs.add_subparsers(dest="docs_action", required=True)
    ing = ds.add_parser(
        "ingest", help="read a folder (default: data/docint/corpus), build sections and chunks, store them"
    )
    ing.add_argument("folder", nargs="?", help="a folder with an optional manifest.json")
    show = ds.add_parser("show", help="list documents, or one document's chunks with their where-am-I lines")
    show.add_argument("--as-of", dest="as_of", help="only versions valid on this date (YYYY-MM-DD)")
    show.add_argument("--doc", help="a document id such as ACME-SUPPLY@1")
    ds.add_parser("check", help="integrity rules for the stored corpus (exit 1 if one is broken)")
    ds.add_parser("index", help="embed the stored chunks and fill the vector index (saves the model name per chunk)")
    sch = ds.add_parser("search", help="find chunks: keyword, vector, hybrid (rank fusion) or rerank (default)")
    sch.add_argument("query")
    sch.add_argument("--mode", choices=("keyword", "vector", "hybrid", "rerank"), default="rerank")
    sch.add_argument("--limit", type=int, default=5)
    sch.add_argument("--as-of", dest="as_of", help="only document versions valid on this date (YYYY-MM-DD)")
    sev = ds.add_parser("search-eval", help="the same questions with and without the where-am-I line, in every mode")
    sev.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/search.json)")
    red = ds.add_parser("redact", help="show what personal-data masking does to a text (nothing is stored)")
    red.add_argument("text")
    ask = ds.add_parser("ask", help="answer a question from the stored corpus, with sources and a rung label")
    ask.add_argument("question")
    ask.add_argument("--as-of", dest="as_of", help="answer from document versions valid on this date (YYYY-MM-DD)")
    ask.add_argument("--json", action="store_true", help="print the answer as JSON")
    aev = ds.add_parser("ask-eval", help="run the golden questions (including ones with no answer) and score them")
    aev.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    add_ops_parser(ds)
    graph = ds.add_parser("graph", help="entities, mentions and links found in the stored corpus")
    gs = graph.add_subparsers(dest="graph_action", required=True)
    gs.add_parser("build", help="extract, check and resolve entities, link references, store the graph")
    gshow = gs.add_parser("show", help="entity counts, merges and open questions; or one entity with its facts")
    gshow.add_argument("--name", help="an entity name or alias, such as 'ABC Limited'")
    gcomm = gs.add_parser("communities", help="the communities and their reports (what whole-collection questions use)")
    gcomm.add_argument("--refresh", action="store_true", help="rebuild them from the current entity graph first")
    gcomm.add_argument("--full", action="store_true", help="print each report in full")
    gs.add_parser("review", help="entity pairs the judge could not decide")
    gdecide = gs.add_parser("decide", help="answer a review question; the answer is kept across rebuilds")
    gdecide.add_argument("pair", help="a pair id from 'docs graph review' (two entity ids joined by ~)")
    gdecide.add_argument("verdict", choices=("same", "different"))
    gundo = gs.add_parser("undo", help="take back a merge (neither entity was ever deleted)")
    gundo.add_argument("same_as", help="a SAME_AS id from 'docs graph show'")
    gs.add_parser("check", help="integrity rules for the entity graph; --prune is 'docs graph prune'")
    geval = gs.add_parser(
        "eval", help="precision and recall per class against the marked sample (exit 1 below the floor)"
    )
    geval.add_argument(
        "gold", nargs="?", help="a JSON file of marked mentions (default: data/docint/gold/entities.json)"
    )
    gs.add_parser("prune", help="remove mentions, entities and facts whose evidence chunk is gone")


def _run(args: argparse.Namespace, app: App, trace: QueryTrace | None = None) -> int:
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
            if trace is not None:
                print("\n" + presenters.query_trace(trace))
        case "release":
            return _release(args, app)
        case "health":
            return _health(args, app)
        case "demo":
            return run_demo(app, s.data_dir / "datasets")
        case "docs":
            return _docs(args, app)
    return 0


def _docs_find(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    match args.docs_action:
        case "redact":
            masked, found = services.redactor.redact(args.text)
            print(masked)
            print("masked: " + (", ".join(f"{n} {k}" for k, n in sorted(found.items())) or "nothing"))
        case "index":
            print(search_report.index_summary(services.search.indexer.index_all()))
        case "search":
            hits = services.search.service.search(args.query, mode=args.mode, limit=args.limit, as_of=args.as_of)
            print(search_report.hits_table(args.query, args.mode, hits))
        case "search-eval":
            path = Path(args.questions) if args.questions else data_dir / "docint" / "gold" / "search.json"
            questions, k = load_questions(path)
            rows = compare_context(services.search.variants, services.search.docs, questions, k)
            print(render_search_eval(rows, len(questions), k))
        case _:
            return _docs_ask(args, services, data_dir)
    return 0


def _docs_ask(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    if args.docs_action == "ask":
        answer = services.qa.answerer.ask(args.question, as_of=args.as_of)
        print(qa_render.to_json(answer) if args.json else qa_render.render(answer))
        return 0
    path = Path(args.questions) if args.questions else data_dir / "docint" / "gold" / "answers.json"
    results = qa_eval.run(services.ops.evaluator, qa_eval.load(path))
    print(qa_eval.render(results))
    return 0 if all(r.passed for r in results) else 1


def _docs(args: argparse.Namespace, app: App) -> int:
    services = app.docint
    if services is None:  # pragma: no cover - build_app always wires it
        raise ValueError("the document-intelligence services are not wired")
    store = services.store
    match args.docs_action:
        case "ingest":
            folder = Path(args.folder) if args.folder else app.settings.data_dir / "docint" / "corpus"
            if not folder.is_dir():
                raise ValueError(f"'{folder}' is not a folder")
            store.ensure_schema()
            watch = Stopwatch()
            entries = entries_from_folder(folder)
            build = services.pipeline.build(entries)
            store.write(build)
            record_ingest(services, build, watch.seconds(), len(entries))
            problems = store.problems()
            print(docint_report.ingest_summary(build, store.counts(), store.next_links(), problems))
            return 0 if build.documents and not problems else 1
        case "show":
            if args.doc:
                found = [d for d in store.documents() if d.id == args.doc]
                if not found:
                    raise ValueError(f"no document '{args.doc}' (run ./run.sh docs ingest first)")
                print(docint_report.document_detail(found[0], store.chunks(found[0].id)))
            else:
                print(docint_report.documents_table(store.documents(args.as_of), args.as_of))
        case "check":
            problems = store.problems()
            print(
                "integrity: ok" if not problems else "\n".join(["integrity: problems", *(f"  - {p}" for p in problems)])
            )
            return 1 if problems else 0
        case "graph":
            return _docs_graph(args, services.graph, app.settings.data_dir)
        case action if action in OPS_ACTIONS:
            return run_ops(args, services, app.settings.data_dir)
        case "redact" | "index" | "search" | "search-eval" | "ask" | "ask-eval":
            return _docs_find(args, services, app.settings.data_dir)
    return 0


def _docs_graph(args: argparse.Namespace, graph: GraphServices, data_dir: Path | None = None) -> int:
    match args.graph_action:
        case "build":
            graph.writer.ensure_schema()
            build = graph.service.build()
            problems = graph.integrity.problems()
            print(graph_report.build_summary(build, problems))
            print(graph_report.communities_line(graph.communities.refresh()))
            return 1 if problems else 0
        case "communities":
            groups = graph.communities.refresh() if args.refresh else graph.communities.communities()
            print(graph_report.communities_table(groups, full=args.full))
        case "show":
            build = graph.reader.load()
            if not args.name:
                print(graph_report.entity_table(build.entities))
                return 0
            found = graph.reader.find(args.name)
            if not found:
                raise ValueError(f"no entity named '{args.name}' (run ./run.sh docs graph build first)")
            canonical = [e for e in found if not e.merged_into] or [
                next(x for x in build.entities if x.id == found[0].merged_into)
            ]
            print("\n\n".join(graph_report.entity_detail(build, e) for e in canonical))
        case "review":
            print(graph_report.review_table(graph.reader.load()))
        case "decide":
            first, _, second = args.pair.partition("~")
            if not second:
                raise ValueError("a pair is two entity ids joined by ~, as shown by 'docs graph review'")
            build = graph.service.decide(first, second, args.verdict)
            print(graph_report.build_summary(build, graph.integrity.problems()))
            print(graph_report.communities_line(graph.communities.refresh()))
        case "undo":
            print(graph_report.build_summary(graph.service.undo(args.same_as), graph.integrity.problems()))
            print(graph_report.communities_line(graph.communities.refresh()))
        case "check":
            problems = graph.integrity.problems()
            print(
                "graph integrity: ok"
                if not problems
                else "\n".join(["graph integrity: problems", *(f"  - {p}" for p in problems)])
            )
            return 1 if problems else 0
        case "eval":
            path = Path(args.gold) if args.gold else (data_dir or Path("data")) / "docint" / "gold" / "entities.json"
            gold, floor = load_gold(path)
            result = evaluate(graph.reader.load(), gold, floor)
            print(render_evaluation(result))
            return 0 if result.passed else 1
        case "prune":
            print(f"removed {graph.integrity.prune()} items that lost their evidence")
    return 0


def _health(args: argparse.Namespace, app: App) -> int:
    items = app.health.check()
    if args.json:
        print(json.dumps({"ready": is_ready(items), "checks": [asdict(i) for i in items]}, indent=2))
    else:
        print(presenters.health(items))
    return 0 if is_ready(items) else 1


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


def _failure(exc: BaseException, uri: str) -> int:
    """Turn an exception into one readable stderr line and an exit status (2: fix the setup, 1: the work failed)."""
    status, message = (
        1,
        f"unexpected failure ({exc.__class__.__name__}: {exc}). Re-run with --log-level DEBUG for details.",
    )
    if isinstance(exc, ConfigError):
        status, message = 2, str(exc)
    elif isinstance(exc, AuthError):
        status = 2
        message = (
            "Neo4j rejected the user and password (check NEO4J_USER and NEO4J_PASSWORD; "
            "after changing the password run ./run.sh reset to recreate the demo volume)."
        )
    elif isinstance(exc, ServiceUnavailable | ConnectionError):
        status, message = (
            2,
            f"cannot reach Neo4j at {uri} ({exc.__class__.__name__}). Run ./run.sh up, or use --offline.",
        )
    elif isinstance(exc, ReleaseError | ValueError):
        message = str(exc)
    elif isinstance(exc, Neo4jError):
        message = f"Neo4j rejected the request ({exc.__class__.__name__}: {exc.message or exc})"
    elif isinstance(exc, KeyboardInterrupt):
        status, message = 130, "interrupted"
    else:
        log.debug("unexpected failure", exc_info=exc)
    print(f"error: {message}", file=sys.stderr)
    return status


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    uri = ""
    try:
        settings = Settings.from_env()
        uri = settings.neo4j_uri
        if args.offline:
            settings = replace(settings, backend="memory", passage_store="memory-keyword")
        configure_logging(args.log_level or settings.log_level, settings.log_format)
        trace = QueryTrace() if getattr(args, "trace", False) else None
        if trace is not None and settings.backend != "neo4j":
            raise ValueError("--trace shows Neo4j queries, so it cannot be used with --offline")
        with build_app(settings, trace=trace) as app:
            return _run(args, app, trace)
    except (KeyboardInterrupt, Exception) as exc:
        return _failure(exc, uri)


if __name__ == "__main__":
    raise SystemExit(main())
