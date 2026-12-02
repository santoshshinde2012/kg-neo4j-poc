"""The ``docs`` command group: the document corpus (ingest, search, ask, graph)."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

from kg_poc.cli.ops import OPS_ACTIONS, OPS_HANDLERS, add_ops_parser
from kg_poc.cli.requester import add_requester_arguments, requester_from
from kg_poc.composition import App
from kg_poc.docint import report as docint_report
from kg_poc.docint.graph import report as graph_report
from kg_poc.docint.graph.evaluation import evaluate, load_gold
from kg_poc.docint.graph.evaluation import render as render_evaluation
from kg_poc.docint.ops import ocr_quality
from kg_poc.docint.ops.ocr_quality import DEFAULT_FLOOR as OCR_FLOOR
from kg_poc.docint.qa import baseline
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.docint.qa import render as qa_render
from kg_poc.docint.search import report as search_report
from kg_poc.docint.search.evaluation import compare_context, load_questions
from kg_poc.docint.search.evaluation import render as render_search_eval
from kg_poc.docint.search.recall import DEFAULT_FLOOR, DEFAULT_K
from kg_poc.docint.search.recall import render as render_recall
from kg_poc.wiring.docint_graph import GraphServices


def add_docs_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the `docs` command group to the parser."""
    docs = sub.add_parser("docs", help="the document corpus: contracts, vendors and policies as sections and chunks")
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
    add_requester_arguments(sch)
    sch.add_argument("--as-of", dest="as_of", help="only document versions valid on this date (YYYY-MM-DD)")
    sev = ds.add_parser("search-eval", help="the same questions with and without the where-am-I line, in every mode")
    sev.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/search.json)")
    add_requester_arguments(sev)
    _add_measure_parsers(ds)
    red = ds.add_parser("redact", help="show what personal-data masking does to a text (nothing is stored)")
    red.add_argument("text")
    ask = ds.add_parser("ask", help="answer a question from the stored corpus, with sources and a rung label")
    ask.add_argument("question")
    ask.add_argument("--as-of", dest="as_of", help="answer from document versions valid on this date (YYYY-MM-DD)")
    ask.add_argument("--json", action="store_true", help="print the answer as JSON")
    add_requester_arguments(ask)
    aev = ds.add_parser("ask-eval", help="run the golden questions (including ones with no answer) and score them")
    aev.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    aev.add_argument(
        "--min-faithfulness", type=float, default=None, help="also exit 1 when the mean faithfulness is below this"
    )
    add_requester_arguments(aev)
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


def _add_measure_parsers(ds: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the commands that measure the stored corpus: vector recall, OCR quality and the answer baseline."""
    _add_vector_recall_parser(ds)
    _add_ocr_quality_parser(ds)
    base = ds.add_parser("answer-baseline", help="the golden questions with the graph off (vector, hybrid) and on")
    base.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/answers.json)")
    add_requester_arguments(base)


def _add_vector_recall_parser(ds: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `docs vector-recall`."""
    vrc = ds.add_parser(
        "vector-recall", help="recall at k of the vector index against an exhaustive search (exit 1 below the floor)"
    )
    vrc.add_argument("questions", nargs="?", help="a JSON file (default: data/docint/gold/search.json)")
    vrc.add_argument("--k", type=int, default=DEFAULT_K, help=f"nearest chunks to compare (default {DEFAULT_K})")
    vrc.add_argument("--min", type=float, default=DEFAULT_FLOOR, help=f"lowest mean recall (default {DEFAULT_FLOOR})")


def _add_ocr_quality_parser(ds: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `docs ocr-quality`."""
    ocr = ds.add_parser("ocr-quality", help="OCR confidence per page for text read from pictures and scans")
    ocr.add_argument(
        "--below", type=float, default=OCR_FLOOR, help=f"pages under this score need review (default {OCR_FLOOR})"
    )
    ocr.add_argument("--strict", action="store_true", help="exit 1 when any page is below the floor")


def _data_dir(app: App) -> Path:
    """The data directory of this run."""
    return app.settings.data_dir


def _ingest(args: argparse.Namespace, app: App) -> int:
    """Handle `docs ingest`: read a folder, build sections and chunks, store them."""
    folder = Path(args.folder) if args.folder else _data_dir(app) / "docint" / "corpus"
    outcome = app.docint.ops.ingest.ingest(folder)
    print(
        docint_report.ingest_summary(
            outcome.build, outcome.counts, outcome.next_links, outcome.problems, outcome.unresolved
        )
    )
    return 0 if outcome.ok else 1


def _show(args: argparse.Namespace, app: App) -> int:
    """Handle `docs show`: list documents, or one document's chunks."""
    store = app.docint.store
    if args.doc:
        found = [d for d in store.documents() if d.id == args.doc]
        if not found:
            raise ValueError(f"no document '{args.doc}' (run ./run.sh docs ingest first)")
        print(docint_report.document_detail(found[0], store.chunks(found[0].id)))
    else:
        print(docint_report.documents_table(store.documents(args.as_of), args.as_of))
    return 0


def _check(_args: argparse.Namespace, app: App) -> int:
    """Handle `docs check`: the integrity rules for the stored corpus."""
    problems = app.docint.store.problems()
    print("integrity: ok" if not problems else "\n".join(["integrity: problems", *(f"  - {p}" for p in problems)]))
    return 1 if problems else 0


def _graph(args: argparse.Namespace, app: App) -> int:
    """Handle `docs graph ...`."""
    return docs_graph(args, app.docint.graph, _data_dir(app))


def _redact(args: argparse.Namespace, app: App) -> int:
    """Handle `docs redact`: show what personal-data masking does to a text."""
    masked, found = app.docint.redactor.redact(args.text)
    print(masked)
    print("masked: " + (", ".join(f"{n} {k}" for k, n in sorted(found.items())) or "nothing"))
    return 0


def _index(_args: argparse.Namespace, app: App) -> int:
    """Handle `docs index`: embed the stored chunks and fill the vector index."""
    print(search_report.index_summary(app.docint.search.indexer.index_all()))
    return 0


def _search(args: argparse.Namespace, app: App) -> int:
    """Handle `docs search`: find chunks."""
    scope = app.docint.access.scope(requester_from(args))
    hits = app.docint.search.service.search(args.query, mode=args.mode, limit=args.limit, as_of=args.as_of, scope=scope)
    print(search_report.hits_table(args.query, args.mode, hits))
    return 0


def _search_eval(args: argparse.Namespace, app: App) -> int:
    """Handle `docs search-eval`: the same questions with and without the where-am-I line."""
    path = Path(args.questions) if args.questions else _data_dir(app) / "docint" / "gold" / "search.json"
    questions, k = load_questions(path)
    search = app.docint.search
    allowed = app.docint.access.scope(requester_from(args)).allowed
    print(render_search_eval(compare_context(search.variants, search.docs, questions, k, allowed), len(questions), k))
    return 0


def _vector_recall(args: argparse.Namespace, app: App) -> int:
    """Handle `docs vector-recall`: how much the approximate (quantized) vector index loses."""
    path = Path(args.questions) if args.questions else _data_dir(app) / "docint" / "gold" / "search.json"
    questions, _k = load_questions(path)
    report = app.docint.search.recall.measure([q.text for q in questions], args.k)
    print(render_recall(report, args.min))
    return 0 if report.mean >= args.min else 1


def _ocr_quality(args: argparse.Namespace, app: App) -> int:
    """Handle `docs ocr-quality`: which pages were read by OCR with low confidence."""
    pages = ocr_quality.measure(app.docint.store)
    print(ocr_quality.render(pages, args.below))
    return 1 if args.strict and ocr_quality.below(pages, args.below) else 0


def _answer_baseline(args: argparse.Namespace, app: App) -> int:
    """Handle `docs answer-baseline`: is the graph worth it on these questions."""
    path = Path(args.questions) if args.questions else _data_dir(app) / "docint" / "gold" / "answers.json"
    qa = app.docint.qa
    configs = baseline.compare(qa.baselines, qa_eval.load(path), requester_from(args), qa.judge)
    print(baseline.render(configs))
    return 0


def _ask(args: argparse.Namespace, app: App) -> int:
    """Handle `docs ask`: answer a question over the documents."""
    answer = app.docint.qa.answerer.ask(args.question, as_of=args.as_of, requester=requester_from(args))
    print(qa_render.to_json(answer) if args.json else qa_render.render(answer))
    return 0


def _ask_eval(args: argparse.Namespace, app: App) -> int:
    """Handle `docs ask-eval`: run the golden questions and score them."""
    path = Path(args.questions) if args.questions else _data_dir(app) / "docint" / "gold" / "answers.json"
    results = qa_eval.run(app.docint.ops.evaluator, qa_eval.load(path), requester_from(args), app.docint.qa.judge)
    print(qa_eval.render(results))
    faithful = qa_eval.faithfulness_of(results)
    too_low = args.min_faithfulness is not None and faithful is not None and faithful < args.min_faithfulness
    return 0 if all(r.passed for r in results) and not too_low else 1


def _ops_handler(action: str) -> DocsHandler:
    """Adapt an operations handler, which takes the services and data directory, to the `docs` handler shape."""
    handler = OPS_HANDLERS[action]
    return lambda args, app: handler(args, app.docint, _data_dir(app))


DocsHandler = Callable[[argparse.Namespace, App], int]

DOCS_HANDLERS: dict[str, DocsHandler] = {
    "ingest": _ingest,
    "show": _show,
    "check": _check,
    "graph": _graph,
    "redact": _redact,
    "index": _index,
    "search": _search,
    "search-eval": _search_eval,
    "vector-recall": _vector_recall,
    "ocr-quality": _ocr_quality,
    "answer-baseline": _answer_baseline,
    "ask": _ask,
    "ask-eval": _ask_eval,
    **{action: _ops_handler(action) for action in OPS_ACTIONS},
}


def run_docs(args: argparse.Namespace, app: App) -> int:
    """Run a `docs` subcommand and return the exit code. To add one, add a parser entry and a handler above."""
    return DOCS_HANDLERS[args.docs_action](args, app)


def _graph_build(_args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph build`: extract, check and resolve entities, store the graph."""
    graph.writer.ensure_schema()
    build = graph.service.build()
    problems = graph.integrity.problems()
    print(graph_report.build_summary(build, problems))
    print(graph_report.communities_line(graph.communities.refresh()))
    return 1 if problems else 0


def _graph_communities(args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph communities`."""
    groups = graph.communities.refresh() if args.refresh else graph.communities.communities()
    print(graph_report.communities_table(groups, full=args.full))
    return 0


def _graph_show(args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph show`: entity counts and merges, or one entity with its facts."""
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
    return 0


def _graph_review(_args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph review`: the pairs the judge could not decide."""
    print(graph_report.review_table(graph.reader.load()))
    return 0


def _graph_decide(args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph decide`: answer a review question."""
    first, _, second = args.pair.partition("~")
    if not second:
        raise ValueError("a pair is two entity ids joined by ~, as shown by 'docs graph review'")
    build = graph.service.decide(first, second, args.verdict)
    print(graph_report.build_summary(build, graph.integrity.problems()))
    print(graph_report.communities_line(graph.communities.refresh()))
    return 0


def _graph_undo(args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph undo`: take back a merge."""
    print(graph_report.build_summary(graph.service.undo(args.same_as), graph.integrity.problems()))
    print(graph_report.communities_line(graph.communities.refresh()))
    return 0


def _graph_check(_args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph check`: the integrity rules for the entity graph."""
    problems = graph.integrity.problems()
    lines = ["graph integrity: problems", *(f"  - {p}" for p in problems)] if problems else ["graph integrity: ok"]
    print("\n".join(lines))
    return 1 if problems else 0


def _graph_eval(args: argparse.Namespace, graph: GraphServices, data_dir: Path) -> int:
    """Handle `docs graph eval`: precision and recall per class against the marked sample."""
    path = Path(args.gold) if args.gold else data_dir / "docint" / "gold" / "entities.json"
    gold, floor = load_gold(path)
    result = evaluate(graph.reader.load(), gold, floor)
    print(render_evaluation(result))
    return 0 if result.passed else 1


def _graph_prune(_args: argparse.Namespace, graph: GraphServices, _data_dir: Path) -> int:
    """Handle `docs graph prune`: remove what lost its evidence."""
    print(f"removed {graph.integrity.prune()} items that lost their evidence")
    return 0


GraphHandler = Callable[[argparse.Namespace, GraphServices, Path], int]

GRAPH_HANDLERS: dict[str, GraphHandler] = {
    "build": _graph_build,
    "communities": _graph_communities,
    "show": _graph_show,
    "review": _graph_review,
    "decide": _graph_decide,
    "undo": _graph_undo,
    "check": _graph_check,
    "eval": _graph_eval,
    "prune": _graph_prune,
}


def docs_graph(args: argparse.Namespace, graph: GraphServices, data_dir: Path | None = None) -> int:
    """Run a `docs graph` subcommand and return the exit code. To add one, add a parser entry and a handler above."""
    return GRAPH_HANDLERS[args.graph_action](args, graph, data_dir or Path("data"))
