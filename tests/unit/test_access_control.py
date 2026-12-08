"""Access control: the rules stored at intake decide what a question may read, search, walk, count and summarize."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import pytest

from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.access import (
    AclPolicy,
    NullAccessAuditor,
    OpenPolicy,
    Requester,
    Scope,
    rules_in,
)
from kg_poc.docint.graph.communities.memory_store import InMemoryCommunityStore
from kg_poc.docint.graph.communities.model import Community
from kg_poc.docint.graph.communities.service import StoredCommunities
from kg_poc.docint.graph.model import Entity, Fact, GraphBuild, Mention
from kg_poc.docint.qa.cypher import CountingHandler, RuleCypherPlanner
from kg_poc.docint.qa.graph_walk import entities_in, visible_entities, walk
from kg_poc.docint.qa.model import AskContext, Rung
from kg_poc.docint.qa.statistics import CorpusStatistics
from tests.contracts.docstore_contract import sample_build
from tests.helpers import ANALYST

NOTICE = "What is the notice period for the Globex contract?"  # GLOBEX-ORION@1: procurement and legal
PRICE = "What is the unit price of Widget-X?"  # ACME-SUPPLY: procurement and legal
RISK = "What is the single-source risk for Widget-X?"  # VENDOR-RISKS@1: risk and procurement
INTERN = Requester.of("ivan", ["interns"])
LEGAL = Requester.of("lena", ["legal"])
RISK_ANALYST = Requester.of("rita", ["risk"])


@pytest.fixture
def app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    app.docint.graph.communities.refresh()
    return app


def _events(app: App, kind: str | None = None) -> list[Any]:
    found = app.docint.ops.auditor.events("access_denied")
    return [e for e in found if kind is None or e.subject == kind]


# ------------------------------------------------------------------ the rules


def test_a_requester_needs_a_matching_rule_and_everything_else_is_denied() -> None:
    policy = AclPolicy()
    acl = ("group:procurement", "user:uma", "fs-owner:ola", "fs-mode:-rw-r--r--")
    assert policy.allows(Requester.of("sam", ["procurement"]), acl)
    assert policy.allows(Requester.of("uma"), acl)
    assert not policy.allows(Requester.of("sam", ["sales"]), acl)
    assert not policy.allows(Requester.of("ola"), acl), "the owner on disk is a fact, not a grant"
    assert not policy.allows(None, acl), "no requester sees nothing"
    assert not policy.allows(Requester.of(" ", ["procurement"]), acl), "a blank user is no requester"
    assert not policy.allows(Requester.of("sam", ["procurement"]), ()), "an unlabeled document is denied"
    assert not policy.allows(Requester.of("sam", ["procurement"]), ("fs-owner:sam", "fs-mode:-rw-r--r--"))
    assert policy.allows(Requester.of("anyone"), ("public",))
    assert not policy.allows(None, ("public",)), "public still needs an identified requester"
    assert OpenPolicy().allows(None, ())
    assert rules_in(acl) == ("group:procurement", "user:uma")
    assert Requester.of(" Sam ", [" a ", "", "b"]) == Requester("Sam", frozenset({"a", "b"}))


def test_the_guard_builds_a_scope_and_reports_what_it_withheld_by_id(app: App) -> None:
    guard = app.docint.access
    scope = guard.scope(LEGAL)
    assert "GLOBEX-ORION@1" in scope.allowed
    assert "PROCUREMENT-POLICY@2" in scope.allowed
    assert scope.denied == {"VENDOR-RISKS@1", "VENDOR-MASTER@1"}
    assert scope.permits("ACME-SUPPLY@1")
    assert not scope.permits("VENDOR-RISKS@1")
    nothing = guard.scope(None)
    assert not nothing.allowed
    assert {e.subject for e in _events(app)} == {"document", "requester"}
    only = next(e for e in _events(app, "document") if e.actor == "lena")
    assert only.detail["ids"] == ["VENDOR-MASTER@1", "VENDOR-RISKS@1"]
    assert only.detail["count"] == 2
    assert only.detail["groups"] == ["legal"]
    assert Scope.nothing().permits("x") is False
    Scope.nothing().deny("document", ["x"])  # no auditor, nothing happens
    NullAccessAuditor().denied(None, "document", ["x"])


# ------------------------------------------------------------------ questions


def test_a_requester_gets_the_answer_only_from_documents_the_rules_allow(app: App) -> None:
    ask = app.docint.qa.answerer.ask
    allowed = ask(NOTICE, requester=LEGAL)
    assert allowed.rung is Rung.ANSWER
    assert "45 days" in allowed.text
    assert allowed.asked_by == "lena"
    denied = ask(NOTICE, requester=INTERN)
    assert denied.rung is Rung.DECLINE
    assert not denied.evidence
    assert "45" not in denied.text
    assert ask(NOTICE, requester=None).rung is Rung.DECLINE
    other = ask(NOTICE, requester=RISK_ANALYST)
    assert "GLOBEX-ORION@1" not in {i.doc_id for i in other.evidence}
    assert "45 days" not in other.text
    assert "VENDOR-RISKS@1" in {i.doc_id for i in ask(RISK, requester=RISK_ANALYST).evidence}
    assert "VENDOR-RISKS@1" not in {i.doc_id for i in ask(RISK, requester=LEGAL).evidence}


def test_a_denied_question_reads_like_a_missing_answer(app: App) -> None:
    ask = app.docint.qa.answerer.ask
    denied = ask(NOTICE, requester=INTERN)
    missing = ask("What is the notice period for the Zephyr contract?", requester=INTERN)
    assert denied.rung is missing.rung
    assert denied.cause is missing.cause
    assert "Globex" not in denied.text.replace("Globex contract", "")


def test_every_denial_is_audited_by_id_and_never_with_content(app: App) -> None:
    app.docint.qa.answerer.ask(NOTICE, requester=INTERN)
    app.docint.qa.answerer.ask(PRICE, requester=INTERN)
    events = _events(app)
    assert events
    assert {e.actor for e in events} == {"ivan"}
    blob = json.dumps([dict(e.detail) | {"subject": e.subject} for e in events])
    for secret in ("45 days", "13.50", "Widget", "Globex Services", "Acme Supply Agreement", "notice"):
        assert secret not in blob
    ids = {i for e in events if e.subject == "document" for i in e.detail["ids"]}
    assert {"GLOBEX-ORION@1", "ACME-SUPPLY@2"} <= ids
    asks = app.docint.ops.auditor.events("ask")
    assert {e.actor for e in asks} == {"ivan"}


def test_no_requester_is_denied_and_logged_as_anonymous(app: App) -> None:
    answer = app.docint.qa.answerer.ask(NOTICE)
    assert answer.rung is Rung.DECLINE
    assert not answer.evidence
    assert {e.actor for e in _events(app)} == {"anonymous"}
    assert {e.detail["reason"] for e in _events(app, "requester")} == {"no requester"}


def test_search_finds_only_chunks_of_readable_documents(app: App) -> None:
    search = app.docint.search.service
    guard = app.docint.access
    everything = {h.chunk.doc_id for h in search.search("notice period days", mode="hybrid", limit=20)}
    assert "GLOBEX-ORION@1" in everything
    for mode in ("keyword", "vector", "hybrid", "rerank"):
        hits = search.search("notice period days", mode=mode, limit=20, scope=guard.scope(INTERN))
        assert {h.chunk.doc_id for h in hits} <= {"PROCUREMENT-POLICY@1", "PROCUREMENT-POLICY@2"}, mode
        assert not search.search("notice period days", mode=mode, limit=20, scope=guard.scope(None)), mode
    dated = search.search("notice", mode="keyword", limit=20, as_of="2026-03-15", scope=guard.scope(LEGAL))
    assert dated
    assert all(h.chunk.doc_id in guard.scope(LEGAL).allowed for h in dated)


# ------------------------------------------------------------------ graph walks


def _entity(eid: str, name: str, label: str = "Organization") -> Entity:
    return Entity(eid, name, label, (), 1.0, 1)


def _mention(mid: str, doc: str, entity: str) -> Mention:
    return Mention(mid, f"{doc}:c1", doc, entity, "Organization", 1.0, "s", "r", "x", entity_id=entity)


def _fact(fid: str, a: str, b: str, doc: str) -> Fact:
    return Fact(fid, a, b, "SUPPLIES", "", 1.0, f"{a} supplies {b}", f"{doc}:c1", doc, "r")


def _chain() -> GraphBuild:
    """A supplies B in an open document; B supplies C, and C supplies D, in a restricted one."""
    return GraphBuild(
        run_id="r",
        entities=(_entity("A", "Alpha"), _entity("B", "Bravo"), _entity("C", "Secretco"), _entity("D", "Hiddenco")),
        mentions=(
            _mention("m1", "OPEN@1", "A"),
            _mention("m2", "OPEN@1", "B"),
            _mention("m3", "SECRET@1", "B"),
            _mention("m4", "SECRET@1", "C"),
            _mention("m5", "SECRET@1", "D"),
        ),
        facts=(
            _fact("f1", "A", "B", "OPEN@1"),
            _fact("f2", "B", "C", "SECRET@1"),
            _fact("f3", "C", "D", "SECRET@1"),
        ),
    )


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def denied(self, requester: Requester | None, kind: str, ids: Any) -> None:  # noqa: ARG002
        self.calls.append((kind, tuple(ids)))


def test_a_graph_walk_never_follows_a_link_the_requester_cannot_see() -> None:
    build = _chain()
    recorder = _Recorder()
    scope = Scope(INTERN, frozenset({"OPEN@1"}), frozenset({"SECRET@1"}), recorder)
    result = walk(build, {"A"}, scope=scope)
    assert [f.id for f in result.facts] == ["f1"]
    reached = {f.source_id for f in result.facts} | {f.target_id for f in result.facts}
    assert reached == {"A", "B"}, "the node behind the hidden link is never reached"
    assert recorder.calls == [("fact", ("f2",))]
    open_scope = Scope(INTERN, frozenset({"OPEN@1", "SECRET@1"}), frozenset())
    assert [f.id for f in walk(build, {"A"}, scope=open_scope).facts] == ["f1", "f2"]
    assert [f.id for f in walk(build, {"A"}, scope=open_scope, depth=3).facts] == ["f1", "f2", "f3"]
    assert [f.id for f in walk(build, {"A"}).facts] == ["f1", "f2"], "without a scope the walk is unfiltered"


def test_a_walk_starting_inside_hidden_territory_finds_nothing() -> None:
    build = _chain()
    scope = Scope(INTERN, frozenset({"OPEN@1"}), frozenset({"SECRET@1"}))
    assert walk(build, {"C"}, scope=scope).facts == ()
    assert visible_entities(build, scope) == {"A", "B"}
    named = entities_in("Does Secretco supply Hiddenco and Alpha?", build, visible_entities(build, scope))
    assert [e.name for e in named] == ["Alpha"], "a question cannot name a node it cannot see"
    assert {e.name for e in entities_in("Secretco", build)} == {"Secretco"}


def test_an_alias_merged_into_a_visible_entity_does_not_open_the_hidden_documents() -> None:
    base = _chain()
    alias = Entity("B2", "Bravo Ltd", "Organization", (), 1.0, 1, merged_into="B")
    hidden_alias = Mention(
        "m9", "SECRET@1:c2", "SECRET@1", "Bravo Ltd", "Organization", 1.0, "s", "r", "x", entity_id="B2"
    )
    build = GraphBuild(
        run_id="r",
        entities=(*base.entities, alias),
        mentions=(*base.mentions, hidden_alias),
        facts=(*base.facts, _fact("f4", "B2", "D", "SECRET@1")),
    )
    scope = Scope(INTERN, frozenset({"OPEN@1"}), frozenset({"SECRET@1"}))
    assert {f.id for f in walk(build, {"A"}, scope=scope).facts} == {"f1"}


def test_the_linked_path_gives_a_requester_only_facts_from_readable_documents(app: App) -> None:
    question = "Who is party to the Acme supply agreement and who supplies Orion?"
    full = app.docint.qa.answerer.ask(question, requester=ANALYST)
    assert {i.doc_id for i in full.evidence} - {"PROCUREMENT-POLICY@2"}
    narrow = app.docint.qa.answerer.ask(question, requester=RISK_ANALYST)
    readable = app.docint.access.scope(RISK_ANALYST).allowed
    assert {i.doc_id for i in narrow.evidence} <= readable
    assert all(i.doc_id in readable for i in narrow.related)
    assert {e.subject for e in _events(app)} >= {"document"}


# ------------------------------------------------------------------ communities


def test_a_community_is_shown_only_when_every_document_behind_it_is_readable() -> None:
    store = InMemoryCommunityStore()
    store.replace(
        [
            Community("C001", "Open group", "Alpha and Bravo trade.", ("A", "B", "C"), ("OPEN@1",)),
            Community("C002", "Mixed group", "Alpha, Bravo and Secretco.", ("A", "B", "C"), ("OPEN@1", "SECRET@1")),
            Community("C003", "Secret group", "Secretco and Hiddenco.", ("C", "D", "E"), ("SECRET@1",)),
            Community("C004", "Unsourced group", "Nobody knows.", ("F", "G", "H"), ()),
        ]
    )
    recorder = _Recorder()
    scope = Scope(INTERN, frozenset({"OPEN@1"}), frozenset({"SECRET@1"}), recorder)
    lookup = StoredCommunities(store)
    assert [t for t, _ in lookup.summaries("tell me everything", 10, scope)] == ["Open group"]
    assert recorder.calls == [("community", ("C002", "C003", "C004"))]
    assert lookup.summaries("Secretco", 10, Scope.nothing()) == []


def test_the_big_picture_never_summarizes_documents_the_requester_cannot_read(app: App) -> None:
    question = "Give me the big picture across all contracts"
    assert app.docint.qa.answerer.ask(question, requester=ANALYST).evidence
    answer = app.docint.qa.answerer.ask(question, requester=INTERN)
    assert not {"Acme", "Globex", "Orion", "ABC"} & set(answer.text.replace(",", " ").split())
    assert "community" in {e.subject for e in _events(app)}


# ------------------------------------------------------------------ tables and counts


def test_a_table_question_reads_only_tables_of_readable_documents(app: App) -> None:
    ask = app.docint.qa.answerer.ask
    allowed = ask(PRICE, requester=LEGAL)
    assert allowed.route.path == "sheet"
    assert "13.50" in allowed.text or "12.00" in allowed.text
    denied = ask(PRICE, requester=INTERN)
    assert denied.rung is Rung.DECLINE
    assert not any(i.kind == "table" for i in denied.evidence)
    assert "13.50" not in denied.text
    assert "12.00" not in denied.text
    total = ask("What is the total of the unit price column?", requester=INTERN)
    assert not total.evidence
    assert "table" in {e.subject for e in _events(app)}


class _Runner:
    def __init__(self) -> None:
        self.calls: list[Mapping[str, Any]] = []

    def run(self, text: str, params: Mapping[str, Any], *, timeout_s: float, max_rows: int) -> list[dict[str, Any]]:  # noqa: ARG002
        assert "$docs" in text
        self.calls.append(params)
        return []


def test_a_count_query_is_bound_to_the_readable_documents(app: App) -> None:
    runner = _Runner()
    handler = CountingHandler(app.docint.store, RuleCypherPlanner(app.docint.graph.reader), runner)
    scope = app.docint.access.scope(LEGAL)
    handler.gather("How many of each type are there?", AskContext(scope=scope))
    assert runner.calls[0]["docs"] == sorted(scope.allowed)
    assert "VENDOR-RISKS@1" not in runner.calls[0]["docs"]
    runner.calls.clear()
    handler.gather("How many of each type are there?", AskContext())
    assert runner.calls[0]["docs"] == [], "no scope, no documents"


def test_a_query_that_does_not_bind_the_documents_is_refused_before_it_runs(app: App) -> None:
    class Open:
        template = describe = "open"
        params: Mapping[str, Any] = {}
        text = "MATCH (e:Entity) RETURN e.name AS name"

    class Planner:
        def plan(self, question: str, scope: Scope) -> Any:  # noqa: ARG002
            return Open()

        def revise(self, plan: Any, problem: str) -> None:  # noqa: ARG002
            return None

    runner = _Runner()
    out = CountingHandler(app.docint.store, Planner(), runner).gather(
        "x", AskContext(scope=app.docint.access.scope(ANALYST))
    )
    assert not runner.calls
    assert not out
    assert "may read" in out.notes[0]


def test_the_planner_cannot_name_an_entity_the_requester_cannot_see(app: App) -> None:
    planner = RuleCypherPlanner(app.docint.graph.reader)
    build = app.docint.graph.reader.load()
    seen = visible_entities(build, app.docint.access.scope(INTERN))
    hidden_orgs = [e for e in build.entities if e.label == "Organization" and not e.merged_into and e.id not in seen]
    assert hidden_orgs, "the sample has organizations only restricted documents mention"
    for org in hidden_orgs:
        question = f"How many contracts is {org.name} party to?"
        assert planner.plan(question, app.docint.access.scope(ANALYST)) is not None
        plan = planner.plan(question, app.docint.access.scope(INTERN))
        assert plan is None or org.name not in plan.describe


def test_term_statistics_ignore_documents_the_requester_cannot_read(app: App) -> None:
    stats = CorpusStatistics(app.docint.store)
    everyone = stats.weights({"widget"}, app.docint.access.scope(ANALYST))
    intern = stats.weights({"widget"}, app.docint.access.scope(INTERN))
    assert everyone != intern, "a word seen only in restricted documents must not move the weights"


# ------------------------------------------------------------------ the command line


def _run_cli(app: App, *words: str) -> int:
    return _run(_parser().parse_args(["docs", *words]), app)


def test_the_commands_need_a_requester_and_say_how_to_give_one(
    app: App, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KG_USER")
    monkeypatch.delenv("KG_GROUPS")
    for words in (
        ["ask", NOTICE],
        ["search", "notice"],
        ["search-eval"],
        ["ask-eval"],
        ["quality"],
        ["canary"],
        ["compare"],
    ):
        with pytest.raises(ConfigError, match="who is asking"):
            _run_cli(app, *words)
    assert _run_cli(app, "ask", NOTICE, "--user", "lena", "--group", "legal") == 0
    assert "45 days" in capsys.readouterr().out


def test_the_options_override_the_environment_and_groups_repeat(
    app: App, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("KG_USER", "ivan")
    monkeypatch.setenv("KG_GROUPS", "interns")
    assert _run_cli(app, "ask", NOTICE) == 0
    assert "45 days" not in capsys.readouterr().out
    assert _run_cli(app, "ask", NOTICE, "--user", "lena", "--group", "sales", "--group", "legal") == 0
    assert "45 days" in capsys.readouterr().out
    assert _run_cli(app, "search", "notice", "--mode", "keyword", "--user", "ivan", "--group", "interns") == 0
    assert "GLOBEX-ORION" not in capsys.readouterr().out


def test_the_golden_questions_run_as_the_requester_and_fail_for_one_who_sees_nothing(
    app: App, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run_cli(app, "ask-eval", "--user", "ivan", "--group", "interns") == 1
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "42 of 44" not in out
    assert _run_cli(app, "ask-eval") == 1  # in memory the two counting questions have no database
    assert "42 of 44 as expected" in capsys.readouterr().out
