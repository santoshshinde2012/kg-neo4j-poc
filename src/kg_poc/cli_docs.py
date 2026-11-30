"""The ``docs`` command group: the article-shaped corpus (ingest, search, ask, graph)."""

from __future__ import annotations

import argparse
from pathlib import Path

from kg_poc.cli_ops import OPS_ACTIONS, Stopwatch, add_ops_parser, record_ingest, run_ops
from kg_poc.composition import App
from kg_poc.docint import report as docint_report
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.graph import report as graph_report
from kg_poc.docint.graph.evaluation import evaluate, load_gold
from kg_poc.docint.graph.evaluation import render as render_evaluation
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.docint.qa import render as qa_render
from kg_poc.docint.search import report as search_report
from kg_poc.docint.search.evaluation import compare_context, load_questions
from kg_poc.docint.search.evaluation import render as render_search_eval
from kg_poc.wiring.docint import DocIntServices
from kg_poc.wiring.docint_graph import GraphServices


def add_docs_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the `docs` command group to the parser."""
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


def _docs_find(args: argparse.Namespace, services: DocIntServices, data_dir: Path) -> int:
    """Handle `docs find`: search the chunks."""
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
    """Handle `docs ask`: answer a question over the documents."""
    if args.docs_action == "ask":
        answer = services.qa.answerer.ask(args.question, as_of=args.as_of)
        print(qa_render.to_json(answer) if args.json else qa_render.render(answer))
        return 0
    path = Path(args.questions) if args.questions else data_dir / "docint" / "gold" / "answers.json"
    results = qa_eval.run(services.ops.evaluator, qa_eval.load(path))
    print(qa_eval.render(results))
    return 0 if all(r.passed for r in results) else 1


def run_docs(args: argparse.Namespace, app: App) -> int:
    """Run a `docs` subcommand and return the exit code."""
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
            return docs_graph(args, services.graph, app.settings.data_dir)
        case action if action in OPS_ACTIONS:
            return run_ops(args, services, app.settings.data_dir)
        case "redact" | "index" | "search" | "search-eval" | "ask" | "ask-eval":
            return _docs_find(args, services, app.settings.data_dir)
    return 0


def docs_graph(args: argparse.Namespace, graph: GraphServices, data_dir: Path | None = None) -> int:
    """Run a `docs graph` subcommand and return the exit code."""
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
