"""Communities: detection, reports, the big-picture answer path, refresh after a delete, and the commands."""

from __future__ import annotations

import pytest
from neo4j.exceptions import ClientError

from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.neo4j_leiden import Neo4jLeidenDetector
from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.access import Scope
from kg_poc.docint.graph.communities.detect import LouvainDetector
from kg_poc.docint.graph.communities.memory_store import InMemoryCommunityStore
from kg_poc.docint.graph.communities.model import Community
from kg_poc.docint.graph.communities.service import StoredCommunities
from kg_poc.docint.qa.model import Rung
from tests.contracts.community_store_contract import check_community_store_contract
from tests.contracts.docstore_contract import sample_build
from tests.helpers import ANALYST

EVERYONE = Scope(None, frozenset({"A@1", "G@1"}), frozenset())

BIG_PICTURE = "Give me the big picture across all contracts"


def _app(*, communities: bool) -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    if communities:
        app.docint.graph.communities.refresh()
    return app


def test_two_tight_groups_with_one_bridge_are_found_and_the_result_is_stable() -> None:
    edges = {("a", "b"): 1.0, ("a", "c"): 1.0, ("b", "c"): 1.0, ("x", "y"): 1.0, ("x", "z"): 1.0, ("y", "z"): 1.0}
    edges[("c", "x")] = 1.0
    edges[("q", "q")] = 5.0  # a self link tells nothing
    groups = LouvainDetector().detect(edges)
    assert groups == [{"a", "b", "c"}, {"x", "y", "z"}]
    assert LouvainDetector().detect(dict(reversed(list(edges.items())))) == groups
    assert LouvainDetector().detect({}) == []
    assert LouvainDetector().detect({("a", "b"): 1.0}) == [{"a", "b"}]
    assert {n for g in groups for n in g} == {"a", "b", "c", "x", "y", "z"}


def test_the_service_builds_reports_from_the_entity_graph_and_rebuilding_changes_nothing() -> None:
    app = _app(communities=False)
    d = app.docint
    assert d is not None
    assert d.graph.communities.communities() == []
    first = d.graph.communities.refresh()
    assert first
    assert [c.id for c in first] == [f"C{n:03d}" for n in range(1, len(first) + 1)]
    assert all(c.size >= 3 and c.summary and c.title and c.doc_ids for c in first)
    assert first == sorted(first, key=lambda c: -c.size)
    entity_ids = {e.id for e in d.graph.reader.load().entities}
    assert all(set(c.members) <= entity_ids for c in first)
    assert len({m for c in first for m in c.members}) == sum(c.size for c in first)  # each entity in one community
    again = d.graph.communities.refresh()
    assert [(c.id, c.title, c.members, c.summary) for c in again] == [
        (c.id, c.title, c.members, c.summary) for c in first
    ]
    assert d.graph.communities.communities() == again
    assert "Clause" not in first[0].title


def test_the_lookup_prefers_matching_reports_and_falls_back_to_the_largest() -> None:
    store = InMemoryCommunityStore()
    store.replace(
        [
            Community("C001", "Acme / ABC", "Acme buys widgets from ABC.", ("a", "b", "c"), ("A@1",)),
            Community("C002", "Globex", "Globex runs sensors for Orion.", ("d", "e", "f", "g"), ("G@1",)),
        ]
    )
    lookup = StoredCommunities(store)
    assert [t for t, _ in lookup.summaries("what do we buy from ABC", 5, EVERYONE)] == ["Acme / ABC"]
    assert [t for t, _ in lookup.summaries("tell me everything", 1, EVERYONE)] == ["Globex"]
    assert StoredCommunities(InMemoryCommunityStore()).summaries("anything", 3, EVERYONE) == []


def test_the_big_picture_question_is_answered_from_reports_and_declines_without_them() -> None:
    without = _app(communities=False)
    assert without.docint.qa.answerer.ask(BIG_PICTURE, requester=ANALYST).rung is Rung.DECLINE
    app = _app(communities=True)
    answer = app.docint.qa.answerer.ask(BIG_PICTURE, requester=ANALYST)
    assert answer.route.path == "big_picture"
    assert answer.rung in {Rung.ANSWER, Rung.WARNING}
    assert answer.claims
    assert {i.kind for i in answer.evidence} == {"community"}
    assert "linked entities" in answer.text


def test_a_delete_refreshes_the_reports_so_they_stop_describing_deleted_facts() -> None:
    app = _app(communities=True)
    d = app.docint
    assert d is not None
    before = d.graph.communities.communities()
    assert any("ACME-SUPPLY@1" in c.doc_ids for c in before)
    d.ops.deletion.delete("ACME-SUPPLY@1")
    after = d.graph.communities.communities()
    assert all("ACME-SUPPLY@1" not in c.doc_ids for c in after)
    assert after != before


def test_the_community_commands(capsys: pytest.CaptureFixture[str]) -> None:
    app = _app(communities=False)

    def run(*words: str) -> str:
        capsys.readouterr()
        assert _run(_parser().parse_args(["docs", "graph", *words]), app) == 0
        return capsys.readouterr().out

    assert "no communities yet" in run("communities")
    out = run("communities", "--refresh")
    assert "communities:" in out
    assert "C001" in out
    assert "Evidence:" not in out
    assert "Evidence:" in run("communities", "--full")
    assert "communities:" in run("build")


def test_the_in_memory_community_store_meets_the_contract() -> None:
    check_community_store_contract(InMemoryCommunityStore(), ("e1", "e2", "e3", "e4"))


# ------------------------------------------------------------------ Leiden through Neo4j Graph Data Science


class _Records:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self.records = rows


class _FakeDriver:
    """Answers the queries of the Leiden detector, so the mapping from rows to groups needs no server."""

    def __init__(self, leiden: list[dict[str, object]], *, version: str = "2026.10.2", has_leiden: int = 1) -> None:
        self.leiden = leiden
        self.version = version
        self.has_leiden = has_leiden
        self.queries: list[str] = []

    def execute_query(self, query: str, params: dict[str, object], database_: str) -> _Records:  # noqa: ARG002
        self.queries.append(query)
        if "gds.version" in query:
            return _Records([{"version": self.version}])
        if "SHOW PROCEDURES" in query:
            return _Records([{"n": self.has_leiden}])
        if "gds.leiden.stream" in query:
            return _Records(self.leiden)
        return _Records([])


def test_leiden_rows_become_sorted_groups_and_the_projection_is_always_dropped() -> None:
    rows: list[dict[str, object]] = [
        {"id": "x", "communityId": 7},
        {"id": "a", "communityId": 3},
        {"id": "y", "communityId": 7},
        {"id": "b", "communityId": 3},
    ]
    driver = _FakeDriver(rows)
    groups = Neo4jLeidenDetector(driver, "neo4j").detect({("a", "b"): 1.0, ("x", "y"): 2.0, ("q", "q"): 5.0})  # type: ignore[arg-type]
    assert groups == [{"a", "b"}, {"x", "y"}]
    drops = [q for q in driver.queries if "gds.graph.drop" in q]
    assert len(drops) == 2, "one drop clears a leftover projection, one cleans up"
    assert driver.queries[-1] == drops[-1]
    assert Neo4jLeidenDetector(driver).detect({}) == []  # type: ignore[arg-type]
    assert Neo4jLeidenDetector(driver).detect({("a", "a"): 1.0}) == []  # type: ignore[arg-type]


def test_a_missing_library_or_a_missing_algorithm_is_reported_and_never_replaced() -> None:
    no_leiden = _FakeDriver([], version="2.0.0", has_leiden=0)
    with pytest.raises(ConfigError, match=r"has no gds.leiden.*KG_COMMUNITIES=louvain"):
        Neo4jLeidenDetector(no_leiden).detect({("a", "b"): 1.0})  # type: ignore[arg-type]

    class NotInstalled(_FakeDriver):
        def execute_query(self, query: str, params: dict[str, object], database_: str) -> _Records:
            if "gds.version" in query:
                raise ClientError("no gds")
            return super().execute_query(query, params, database_)

    with pytest.raises(ConfigError, match=r"Graph Data Science is not installed.*NEO4J_PLUGINS"):
        Neo4jLeidenDetector(NotInstalled([])).version()  # type: ignore[arg-type]
    assert Neo4jLeidenDetector(_FakeDriver([])).version() == "2026.10.2"  # type: ignore[arg-type]


def test_the_community_method_is_a_setting_with_a_checked_value() -> None:
    assert Settings.from_env({"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword"}).communities == "auto"
    with pytest.raises(ConfigError, match="KG_COMMUNITIES"):
        Settings.from_env({"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword", "KG_COMMUNITIES": "x"})
    with pytest.raises(ConfigError, match="KG_COMMUNITIES=leiden needs KG_BACKEND=neo4j"):
        Settings.from_env({"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword", "KG_COMMUNITIES": "leiden"})
    assert Settings.from_env(
        {"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword", "KG_COMMUNITIES": "louvain"}
    )


def test_the_memory_backend_uses_the_plain_python_fallback() -> None:
    from kg_poc.composition import MemoryBackend

    stores = MemoryBackend().stores(Settings(backend="memory", passage_store="memory-keyword"), FixedClock())
    assert isinstance(stores.detector, LouvainDetector)
