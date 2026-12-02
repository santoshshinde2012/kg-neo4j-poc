"""The answer baseline: the golden questions with the graph off (vector, hybrid) and on, path not checked."""

from __future__ import annotations

from pathlib import Path

import pytest

from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.qa import baseline
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.docint.qa.faithfulness import LexicalJudge
from kg_poc.docint.qa.router import FixedRouter
from tests.contracts.docstore_contract import sample_build
from tests.helpers import ANALYST

GOLD = Path(__file__).resolve().parents[2] / "data" / "docint" / "gold" / "answers.json"
IN_MEMORY = 13  # the last two golden questions count rows with Cypher and need Neo4j


@pytest.fixture
def app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    app.docint.graph.communities.refresh()
    return app


def test_the_fixed_router_sends_everything_one_way() -> None:
    route = FixedRouter("simple_fact", "baseline").route("How many organizations are there?")
    assert (route.path, route.reason) == ("simple_fact", "baseline")


def test_the_graph_answers_what_plain_search_cannot(app: App) -> None:
    qa = app.docint.qa
    assert list(qa.baselines) == ["vector only", "hybrid search", "graph and search"]
    assert qa.baselines["graph and search"] is qa.answerer
    configs = baseline.compare(qa.baselines, qa_eval.load(GOLD)[:IN_MEMORY], ANALYST, LexicalJudge())
    by_name = {c.name: c for c in configs}
    full, vector = by_name["graph and search"], by_name["vector only"]
    assert full.passed == IN_MEMORY  # path aside, the full router answers every in-memory golden question
    assert vector.passed < full.passed  # and plain search does not
    assert all(r.answer.route.path == "simple_fact" for r in vector.results)
    assert full.faithfulness == 1.0
    assert 0 < vector.answered <= full.answered
    text = baseline.render(configs)
    assert f"{full.passed:>4} of {IN_MEMORY}" in text
    assert "Questions where the configurations differ:" in text


def test_render_handles_agreement_and_nothing(app: App) -> None:
    qa = app.docint.qa
    same = baseline.compare({"a": qa.answerer, "b": qa.answerer}, qa_eval.load(GOLD)[:2], ANALYST)
    text = baseline.render(same)
    assert "Every configuration gives the same verdict on every question." in text
    assert "n/a" in text  # no judge, no faithfulness
    assert baseline.render([]) == "No configurations to compare."


def test_the_cli_prints_the_comparison(app: App, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    gold = tmp_path / "answers.json"
    gold.write_text(GOLD.read_text())
    capsys.readouterr()
    code = _run(
        _parser().parse_args(["docs", "answer-baseline", str(gold), "--user", "analyst", "--group", "procurement"]), app
    )
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith("Answer baseline:")
    assert "vector only" in out
