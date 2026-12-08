"""Question answering: routing, guarded queries, evidence per path, the answer ladder and the commands."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from kg_poc.adapters.docint.ollama_answers import OllamaGeneral, OllamaWriter
from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.access import AccessGuard, OpenPolicy, Scope
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.docint.qa.ambiguity import DocumentAmbiguity
from kg_poc.docint.qa.conflicts import VersionConflicts
from kg_poc.docint.qa.cypher import (
    _CONTRACTS_OF,
    _CONTRACTS_OF_LOOSE,
    _CONTRACTS_WITH_PRODUCT,
    _LIST_TYPE,
    CountingHandler,
    CypherGuard,
    CypherRejectedError,
    QueryPlan,
    RuleCypherPlanner,
)
from kg_poc.docint.qa.focus import TitleFocus
from kg_poc.docint.qa.general import NoGeneral
from kg_poc.docint.qa.graph_walk import walk
from kg_poc.docint.qa.handlers import BigPictureHandler
from kg_poc.docint.qa.model import AskContext, Cause, Claim, DocAnswer, Evidence, EvidenceItem, Review, Route, Rung
from kg_poc.docint.qa.policy import LadderPolicy
from kg_poc.docint.qa.ports import CypherError
from kg_poc.docint.qa.render import render, to_json
from kg_poc.docint.qa.rewriter import RuleRewriter
from kg_poc.docint.qa.router import RuleRouter
from kg_poc.docint.qa.terms import sentences, stem, support
from kg_poc.docint.qa.writer import ClaimChecker, ExtractiveWriter
from kg_poc.wiring.docint_qa import build_qa_services
from tests.contracts.docstore_contract import sample_build
from tests.helpers import ANALYST


class FakeRunner:
    def __init__(self, *answers: list[dict[str, Any]] | Exception) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, Mapping[str, Any]]] = []

    def run(self, text: str, params: Mapping[str, Any], *, timeout_s: float, max_rows: int) -> list[dict[str, Any]]:  # noqa: ARG002
        self.calls.append((text, params))
        out = self.answers.pop(0) if self.answers else []
        if isinstance(out, Exception):
            raise out
        return out


@pytest.fixture
def app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    return app


def _answerer(app: App, runner: FakeRunner | None = None) -> Any:
    d = app.docint
    assert d is not None
    return build_qa_services(
        app.settings, d.store, d.graph, d.search, access=AccessGuard(d.store, OpenPolicy()), runner=runner
    ).answerer


def _open(app: App) -> Scope:
    """Everything readable: these tests are about routing and evidence, not access (see test_access_control)."""
    return AccessGuard(app.docint.store, OpenPolicy()).scope(None)


def _item(text: str, **kw: Any) -> EvidenceItem:
    base: dict[str, Any] = {"kind": "chunk", "doc_id": "D@1", "doc_title": "Doc", "doc_key": "D", "id": "E1"}
    return EvidenceItem(text=text, **{**base, **kw})


def test_the_router_picks_one_of_five_paths_and_says_why() -> None:
    router = RuleRouter()
    paths = {
        "How many contracts does Acme have?": "counting",
        "How many days notice does Globex need?": "simple_fact",
        "List all vendors": "counting",
        "What is the unit price of Widget-X?": "sheet",
        "Give me the big picture across all contracts": "big_picture",
        "Who supplies the Orion project?": "linked",
        "What is the notice period?": "simple_fact",
        "What is Orion's risk level?": "sheet",
        "Which region has the highest spend?": "sheet",
    }
    for question, path in paths.items():
        route = router.route(question)
        assert route.path == path, question
        assert route.reason


def test_the_guard_allows_a_bounded_read_and_refuses_everything_else() -> None:
    guard = CypherGuard()
    assert guard.check("MATCH (e:Entity) RETURN e.name AS name").endswith("LIMIT 100")
    assert guard.check("MATCH (e:Entity)-[:PARTY_TO]-(c:Entity) RETURN c LIMIT 5;").endswith("LIMIT 5")
    refused = {
        "MATCH (e:Entity) DETACH DELETE e": "DETACH",
        "MATCH (e:Entity) SET e.x = 1 RETURN e": "SET",
        "CREATE (e:Entity) RETURN e": "must start with MATCH",
        "MATCH (e:Entity) RETURN e; MATCH (n) RETURN n": "more than one",
        "MATCH (e:Secret) RETURN e": "label 'Secret'",
        "MATCH (a:Entity)-[:OWNS]->(b:Entity) RETURN a": "relationship 'OWNS'",
        "MATCH (a:Entity)-[:PARTY_TO*1..9]->(b:Entity) RETURN a": "variable-length",
        "MATCH (e:Entity) RETURN e LIMIT 5000": "above 100",
        "MATCH (e:Entity) CALL db.labels() YIELD label RETURN label": "CALL",
        "MATCH (e:Entity) RETURN e // hidden": "comments",
    }
    for text, reason in refused.items():
        with pytest.raises(CypherRejectedError, match=reason):
            guard.check(text)
    assert guard.check(
        "MATCH (e:Entity) WHERE e.name = 'SET DELETE' RETURN e LIMIT 3"
    )  # words inside a string are data


def test_every_query_template_breaks_ties_on_the_chunk_id() -> None:
    # Two chunks of one contract name tie on the name; without a second sort key the row that comes first, and so the
    # chunk the answer cites, depends on how the database happens to scan.
    for text in (_CONTRACTS_OF, _CONTRACTS_OF_LOOSE, _CONTRACTS_WITH_PRODUCT, _LIST_TYPE):
        assert "ORDER BY name, chunk_id LIMIT 100" in text


def test_the_planner_writes_a_template_for_what_the_question_names(app: App) -> None:
    planner = RuleCypherPlanner(app.docint.graph.reader)
    both = planner.plan("Which contracts with ABC Ltd also mention Widget-X?", _open(app))
    assert both is not None
    assert both.template == "contracts_with_product"
    assert both.params["ids"]
    assert both.params["other_ids"]
    contracts = planner.plan("How many contracts is Acme Corp party to?", _open(app))
    assert contracts is not None
    assert contracts.template == "contracts_of"
    revised = planner.revise(contracts, "no rows")
    assert revised is not None
    assert revised.template == "contracts_of_loose"
    assert planner.revise(both, "no rows") is None
    assert planner.plan("List all vendors", _open(app)) is not None
    by_type = planner.plan("How many of each type are there?", _open(app))
    assert by_type is not None
    assert by_type.template == "by_type"
    assert planner.plan("Tell me a story", _open(app)) is None
    guard = CypherGuard()
    for plan in (both, contracts, revised, by_type):
        guard.check(plan.text)


def test_counting_runs_a_guarded_plan_retries_once_and_reports_failures(app: App) -> None:
    docs = app.docint.store
    chunk = docs.chunks("ACME-SUPPLY@1")[0]
    planner = RuleCypherPlanner(app.docint.graph.reader)
    ctx = AskContext(scope=_open(app))
    empty_then_rows = FakeRunner([], [{"name": "Acme Supply Agreement", "chunk_id": chunk.id}])
    evidence = CountingHandler(docs, planner, empty_then_rows).gather("How many contracts is Acme Corp party to?", ctx)
    assert len(empty_then_rows.calls) == 2
    assert evidence.items[0].text.startswith("1 contracts that Acme Corp is party to")
    assert evidence.items[1].doc_id == "ACME-SUPPLY@1"
    assert any("looser" in n for n in evidence.notes)
    failing = FakeRunner(CypherError("timed out"))
    out = CountingHandler(docs, planner, failing).gather("List all vendors", ctx)
    assert not out
    assert "timed out" in out.notes[0]
    assert "no database" in CountingHandler(docs, planner, None).gather("List all vendors", ctx).notes[0]
    assert "no query template" in CountingHandler(docs, planner, FakeRunner()).gather("Tell me a story", ctx).notes[0]

    class Bad:
        template = describe = "bad"
        params: Mapping[str, Any] = {}
        text = "MATCH (e:Entity) WHERE e.id IN $docs DELETE e"

    class BadPlanner:
        def plan(self, question: str, scope: Scope) -> Any:  # noqa: ARG002
            return Bad()

        def revise(self, plan: Any, problem: str) -> None:  # noqa: ARG002
            return None

    runner = FakeRunner()
    refused = CountingHandler(docs, BadPlanner(), runner).gather("x", ctx)
    assert not runner.calls
    assert "not allowed" in refused.notes[0]
    assert QueryPlan("t", {}, "x", "y").template == "x"


def test_a_count_cites_its_rows(app: App) -> None:
    chunks = app.docint.store.chunks("ACME-SUPPLY@1")[:2]
    answerer = _answerer(app, FakeRunner([{"name": "A", "chunk_id": c.id} for c in chunks]))
    answer = answerer.ask("How many contracts is Acme Corp party to?", requester=ANALYST)
    assert answer.route.path == "counting"
    assert answer.claims[0].evidence_ids[0] == "E1"
    assert len(answer.claims[0].evidence_ids) >= 2


def test_answers_by_path_with_sources_versions_and_dates(app: App) -> None:
    answerer = _answerer(app)
    answer = answerer.ask("What is the notice period for the Globex contract?", requester=ANALYST)
    assert answer.rung is Rung.ANSWER
    assert "45 days" in answer.text
    assert {i.doc_id for i in answer.evidence} == {"GLOBEX-ORION@1"}
    august = answerer.ask("What is the unit price of Widget-X?", as_of="2026-08-01", requester=ANALYST)
    assert august.route.path == "sheet"
    assert "13.50" in august.text
    assert "12.00" not in august.text
    both = answerer.ask("What is the unit price of Widget-X?", requester=ANALYST)
    assert both.rung is Rung.WARNING
    assert both.cause is Cause.DOCUMENTS_DISAGREE
    assert "Newest" in both.text
    assert both.text.index("13.50") < both.text.index("12.00")
    total = answerer.ask("What is the total of the unit price column?", as_of="2026-08-01", requester=ANALYST)
    assert "51.5" in total.text
    top = answerer.ask("Which product has the highest unit price?", as_of="2026-08-01", requester=ANALYST)
    assert "Sensor-Y" in top.text
    linked = answerer.ask("Who is party to the Acme supply agreement?", as_of="2026-08-01", requester=ANALYST)
    assert linked.route.path == "linked"
    assert "is party to" in linked.text


def test_the_ladder_declines_asks_back_and_shows_related_items_as_not_an_answer(app: App) -> None:
    answerer = _answerer(app)
    missing = answerer.ask("What is the payment term in the Acme supply agreement?", requester=ANALYST)
    assert missing.rung is Rung.DECLINE
    assert missing.cause is Cause.NOT_IN_DOCUMENTS
    assert missing.related
    assert missing.next_step
    assert "Related, not an answer" in render(missing)
    off_topic = answerer.ask("What is the capital of France?", requester=ANALYST)
    assert off_topic.rung is Rung.DECLINE
    assert "documents" in off_topic.text
    unclear = answerer.ask("How many days notice?", requester=ANALYST)
    assert unclear.cause is Cause.UNCLEAR
    assert 2 <= len(unclear.choices) <= 3
    assert "1. " in render(unclear)
    big = answerer.ask("Give me the big picture across all contracts", requester=ANALYST)
    assert big.rung is Rung.DECLINE
    assert any("community summaries" in n for n in big.notes)
    with pytest.raises(ValueError, match="question is needed"):
        answerer.ask("  ", requester=ANALYST)
    assert answerer.paths == ["big_picture", "counting", "linked", "sheet", "simple_fact"]


def test_a_rewrite_is_tried_once_when_the_first_search_finds_nothing(app: App) -> None:
    answerer = _answerer(app)
    answer = answerer.ask("How can we cancel the Globex contract?", requester=ANALYST)
    assert any("rewritten" in n for n in answer.notes) or answer.rung is not Rung.DECLINE
    assert RuleRewriter().rewrite("How can we cancel it?") == "end"


def test_the_policy_rungs_come_from_checks_not_from_the_writer() -> None:
    weights = {"notice": 2.0, "days": 1.0}
    strong = _item("Either party may end this agreement with 60 days written notice.", id="E1")
    claim = Claim(strong.text, ("E1",))

    def decide(items: list[EvidenceItem], claims: list[Claim], **kw: Any) -> DocAnswer:
        review = Review(
            "notice days", Route("simple_fact", "r"), Evidence(tuple(items), weights=weights), tuple(claims), **kw
        )
        return LadderPolicy().decide(review)

    assert decide([strong], [claim]).rung is Rung.ANSWER
    scan = replace(strong, quality=0.6, page=3)
    low = decide([scan], [claim])
    assert low.rung is Rung.WARNING
    assert "check the page image" in low.warnings[0]
    old = replace(strong, valid_to="2025-01-01", version="1")
    assert any("was replaced" in w for w in decide([old], [claim]).warnings)
    assert any("low confidence" in w for w in decide([replace(strong, low_confidence=True)], [claim]).warnings)
    partial = decide([strong], [claim], removed=(Claim("a made-up number 99", ("E1",)),))
    assert partial.rung is Rung.PARTIAL
    assert "removed" in partial.warnings[0]
    nothing = decide([strong], [])
    assert nothing.rung is Rung.DECLINE
    general = decide([strong], [], general="Paris.")
    assert general.general_knowledge
    assert general.text.startswith("General knowledge, not from your documents")
    thin = LadderPolicy().decide(
        Review("notice and delivery time", Route("simple_fact", "r"), Evidence((strong,), weights=weights), (claim,))
    )
    assert thin.rung is Rung.PARTIAL
    assert "delivery time" in thin.warnings[-1]


def test_claims_are_removed_when_the_sources_do_not_support_them() -> None:
    evidence = Evidence((_item("Either party may end this agreement with 60 days written notice.", id="E1"),))
    ok = Claim("Either party may end this agreement with 60 days written notice.", ("E1",))
    wrong_number = Claim("Either party may end this agreement with 90 days written notice.", ("E1",))
    invented = Claim("The supplier must pay a penalty of five percent.", ("E1",))
    no_cite = Claim("Either party may end this agreement.", ())
    unknown = Claim("Either party may end this agreement.", ("E9",))
    kept, removed = ClaimChecker().check([ok, wrong_number, invented, no_cite, unknown], evidence)
    assert kept == [ok]
    assert removed == [wrong_number, invented, no_cite, unknown]


def test_writers_cite_the_evidence_they_use() -> None:
    items = (
        _item("Intro words. Either party may end it with 60 days written notice.", id="E1", section="Notice period"),
        _item("Nothing relevant here at all.", id="E2"),
        _item("Count line", kind="count", id="E3"),
        _item("row", kind="count_row", id="E4"),
        _item("Acme supplies Widget", kind="fact", id="E5"),
    )
    claims = ExtractiveWriter().write("days notice", Evidence(items))
    texts = {c.text: c.evidence_ids for c in claims}
    assert texts["Either party may end it with 60 days written notice."] == ("E1",)
    assert texts["Count line"] == ("E3", "E4")
    assert "Nothing relevant here at all." not in texts
    seen: list[str] = []

    def post(url: str, body: dict[str, object]) -> dict[str, object]:
        seen.append(f"{url} {body['model']}")
        return {"response": "- 60 days notice [E1]\nno citation here\nSecond claim [E1][E5]"}

    model = OllamaWriter("llama", "http://x", post=post).write("notice", Evidence(items))
    assert [c.evidence_ids for c in model] == [("E1",), ("E1", "E5")]
    assert seen == ["http://x/api/generate llama"]
    kept, removed = ClaimChecker().check(model, Evidence(items))
    assert [c.text for c in kept] == ["60 days notice"]
    assert [c.text for c in removed] == ["Second claim"]
    reply: dict[str, object] = {"response": " It is Paris. "}
    assert OllamaGeneral("m", "http://x", post=lambda _u, _b: reply).answer("capital?") == "It is Paris."
    assert OllamaGeneral("m", "http://x", post=lambda _u, _b: {}).answer("capital?") is None
    assert NoGeneral().answer("capital?") is None


def test_versions_that_disagree_are_found_and_ranked_newest_first() -> None:
    old = _item("Notice is 60 days.", id="E1", doc_id="A@1", doc_key="A", version="1", valid_from="2026-01-01")
    new = replace(old, id="E2", text="Notice is 90 days.", doc_id="A@2", version="2", valid_from="2026-07-01")
    same = replace(old, id="E3", doc_id="A@3", version="3", valid_from="2020-01-01")
    found = VersionConflicts().find(Evidence((old, new)))
    assert len(found) == 1
    assert found[0].newest.id == "E2"
    assert [o.id for o in found[0].older] == ["E1"]
    assert VersionConflicts().find(Evidence((old, same))) == []
    assert VersionConflicts().find(Evidence((old,))) == []


def test_ambiguity_and_focus() -> None:
    a = _item("Notice is 45 days written notice.", id="E1", doc_key="G", doc_title="Globex Contract")
    b = _item("Notice is 30 days written notice.", id="E2", doc_key="S", doc_title="Supplier Contract")
    weights = {"day": 1.0, "notice": 1.0}
    ev = Evidence((a, b), weights=weights)
    assert DocumentAmbiguity().choices("days notice", ev) == ("Globex Contract", "Supplier Contract")
    assert DocumentAmbiguity().choices("days notice in the Globex agreement", ev) == ()
    assert DocumentAmbiguity().choices("days notice", Evidence((a,))) == ()
    far = replace(b, text="Unrelated words only")
    assert DocumentAmbiguity().choices("days notice", Evidence((a, far))) == ()
    narrowed = TitleFocus().narrow("notice in the Globex contract", ev)
    assert [i.id for i in narrowed.items] == ["E1"]
    assert "only that document was used" in narrowed.notes[0]
    assert TitleFocus().narrow("notice please", ev) is ev
    assert TitleFocus().narrow("notice in the Globex contract", Evidence((a,))).items == (a,)


def test_terms_stems_and_sentences() -> None:
    assert stem("policies") == "policy"
    assert stem("payments") == "pay"
    assert stem("class") == "class"
    assert sentences("Acme Corp and A.B.C. Ltd agree. Next one.\nLast") == [
        "Acme Corp and A.B.C. Ltd agree.",
        "Next one.",
        "Last",
    ]
    assert support(set(), "x") == 0.0
    assert support({"alpha", "beta"}, "alpha", {"alpha": 3.0, "beta": 1.0}) == 0.75


def test_the_big_picture_path_uses_a_lookup_when_one_is_given() -> None:
    class Lookup:
        def summaries(self, question: str, limit: int, scope: Scope) -> list[tuple[str, str]]:  # noqa: ARG002
            return [("Supply", "Acme buys from two suppliers.")]

    out = BigPictureHandler(Lookup()).gather("overview", AskContext())
    assert out.items[0].kind == "community"
    assert not BigPictureHandler().gather("overview", AskContext())


def test_the_graph_walk_stops_at_the_fan_out_limit(app: App) -> None:
    build = app.docint.graph.reader.load()
    hub = max(build.entities, key=lambda e: e.mention_count)
    cut = walk(build, {hub.id}, fanout=1, depth=1)
    assert len(cut.facts) <= 1
    assert hub.name in cut.truncated or len(cut.facts) <= 1
    full = walk(build, {hub.id}, depth=2)
    assert len(full.facts) >= len(cut.facts)


def test_the_answer_commands_and_the_golden_questions(
    app: App, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    def run(*words: str) -> tuple[int, str]:
        capsys.readouterr()
        code = _run(_parser().parse_args(["docs", *words]), app)
        return code, capsys.readouterr().out

    code, out = run("ask", "What is the notice period for the Globex contract?")
    assert code == 0
    assert out.startswith("[ANSWER]")
    assert "45 days" in out
    code, out = run("ask", "What is the capital of France?", "--json")
    assert json.loads(out)["rung"] == "could not answer"
    gold = tmp_path / "answers.json"
    gold.write_text(
        json.dumps(
            {
                "questions": [
                    {
                        "question": "What is the notice period for the Globex contract?",
                        "rungs": ["ANSWER"],
                        "path": "simple_fact",
                        "contains": ["45 days"],
                        "doc": "GLOBEX-ORION@1",
                    },
                    {"question": "What is the capital of France?", "rungs": ["DECLINE"], "cause": "NOT_IN_DOCUMENTS"},
                ]
            }
        )
    )
    code, out = run("ask-eval", str(gold))
    assert code == 0
    assert "2 of 2 as expected" in out
    gold.write_text(
        json.dumps(
            {
                "questions": [
                    {
                        "question": "What is the capital of France?",
                        "rungs": ["ANSWER"],
                        "path": "linked",
                        "contains": ["Paris"],
                        "doc": "X@1",
                        "cause": "UNCLEAR",
                    }
                ]
            }
        )
    )
    code, out = run("ask-eval", str(gold))
    assert code == 1
    assert "FAIL" in out
    assert "not cited" in out
    assert to_json(
        _answerer(app).ask("What is the notice period for the Globex contract?", requester=ANALYST)
    ).startswith("{")
    assert qa_eval.load(Path("data/docint/gold/answers.json"))


def test_a_row_is_read_only_when_the_question_names_it_in_full() -> None:
    from kg_poc.docint.qa.handlers import _names_row
    from kg_poc.docint.search.model import tokens

    wanted = set(tokens("What is the unit price of Widget-Z?"))
    assert not _names_row("Widget-X", wanted), "sharing the word Widget is not naming Widget-X"
    assert _names_row("Widget-X", set(tokens("What is the unit price of Widget-X?")))
    assert _names_row("ABC Ltd", set(tokens("tax id of ABC Limited"))), "words without a code letter match loosely"
    assert not _names_row("Globex", wanted)
