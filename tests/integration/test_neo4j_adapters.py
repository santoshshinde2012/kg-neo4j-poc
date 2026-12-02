"""Neo4j adapters against a real server: shared contracts, schema, injection safety and atomic writes."""

from __future__ import annotations

from dataclasses import replace

import pytest
from neo4j import Driver
from neo4j.exceptions import Neo4jError

from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.neo4j_graph import Neo4jGraphStore
from kg_poc.adapters.neo4j_passages import Neo4jPassageStore
from kg_poc.adapters.neo4j_release import Neo4jReleaseRegistry
from kg_poc.composition import App
from kg_poc.domain.answers import AnswerStatus
from kg_poc.domain.model import GraphBatch, IngestReport
from kg_poc.domain.questions import UseContext
from kg_poc.ingest.pipeline import BuildResult
from kg_poc.release.checks import GraphIntegrityCheck
from tests.contracts.graph_contract import check_graph_contract
from tests.contracts.passage_contract import check_passage_contract
from tests.contracts.registry_contract import check_registry_contract
from tests.helpers import V1, instruction, small_batch

pytestmark = pytest.mark.integration


def test_neo4j_graph_store_meets_the_graph_contract(driver: Driver) -> None:
    check_graph_contract(Neo4jGraphStore(driver))


def test_neo4j_fulltext_store_meets_the_passage_contract(driver: Driver) -> None:
    check_passage_contract(Neo4jPassageStore(driver))


def test_neo4j_registry_meets_the_registry_contract(driver: Driver) -> None:
    check_registry_contract(Neo4jReleaseRegistry(driver, FixedClock()))


def test_schema_has_constraints_and_an_online_fulltext_index(neo4j_app: App, driver: Driver) -> None:
    names = {r["name"] for r in driver.execute_query("SHOW CONSTRAINTS YIELD name").records}
    assert {
        "appliance_key",
        "food_key",
        "mode_key",
        "manual_key",
        "instruction_key",
        "alias_key",
        "passage_key",
        "release_id",
        "pointer_name",
    } <= names
    rows = driver.execute_query(
        "SHOW INDEXES YIELD name, type, state WHERE name = 'passage_text' RETURN type, state"
    ).records
    assert [(r["type"], r["state"]) for r in rows] == [("FULLTEXT", "ONLINE")]
    neo4j_app.releases.ensure_schema()  # idempotent


def test_hostile_input_is_data_not_query(neo4j_app: App, driver: Driver) -> None:
    assert neo4j_app.releases.publish(V1).activated
    before = driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
    for food in [
        "Chicken wings' OR 1=1 //",
        "x}) MATCH (n) DETACH DELETE n //",
        'Chicken wings" OR text:*',
        "(((",
        "*:*",
    ]:
        a = neo4j_app.answerer.answer(f"Which appliances can cook {food} in Convection mode?", UseContext())
        assert a.status is AnswerStatus.UNKNOWN_NAME
        w = neo4j_app.answerer.answer(f"What does the Home Oven 600 manual say about {food}?", UseContext())
        assert w.status in (AnswerStatus.ANSWERED, AnswerStatus.NO_EXTRACTED_ASSERTION)
    assert driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"] == before


def test_failed_write_leaves_no_partial_release(driver: Driver) -> None:
    store = Neo4jGraphStore(driver)
    store.reset_all()
    store.ensure_schema()
    poisoned = replace(small_batch(), instructions=(instruction(cook_time={"not": "a primitive"}),))
    with pytest.raises(Neo4jError):
        store.write("R9100", poisoned)
    assert not store.has_release("R9100")
    count = driver.execute_query("MATCH (n {release_id: 'R9100'}) RETURN count(n) AS n").records[0]["n"]
    assert count == 0, "one transaction: entities written before the failure were rolled back"


def test_integrity_gate_catches_an_assertion_with_a_missing_endpoint(driver: Driver) -> None:
    store = Neo4jGraphStore(driver)
    store.reset_all()
    store.ensure_schema()
    batch = replace(small_batch(), instructions=(instruction(food_id="FOOD-NOPE"),))
    store.write("R9200", batch)
    build = BuildResult("t", batch, (), IngestReport(), ("MAN-T@1",))
    result = GraphIntegrityCheck(build, store).run("R9200")
    assert not result.passed
    assert "0 instructions in graph, 1 built" in result.detail
    assert isinstance(batch, GraphBatch)


def test_reset_removes_nodes_left_by_an_older_schema(driver: Driver) -> None:
    store = Neo4jGraphStore(driver)
    driver.execute_query(
        "CREATE (:LegacyNode {release_id: 'R0001', id: 'OLD'})-[:LEGACY_EDGE]->(:LegacyPart {release_id: 'R0001'})"
    )
    store.reset_all()
    left = driver.execute_query("MATCH (n) WHERE n.release_id IS NOT NULL RETURN count(n) AS n").records[0]["n"]
    assert left == 0, "a renamed node label must not leave stale release-scoped facts behind"


def test_neo4j_doc_store_meets_the_corpus_contract(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_docint import Neo4jDocStore
    from tests.contracts.docstore_contract import check_docstore_contract

    check_docstore_contract(Neo4jDocStore(driver))


def test_neo4j_entity_store_meets_the_entity_contract(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_docint import Neo4jDocStore
    from kg_poc.adapters.neo4j_entities import Neo4jEntityStore
    from tests.contracts.entity_store_contract import check_entity_store_contract

    check_entity_store_contract(Neo4jEntityStore(driver), Neo4jDocStore(driver))


def test_neo4j_chunk_search_meets_the_chunk_search_contract(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_docint import Neo4jDocStore
    from kg_poc.adapters.neo4j_search import Neo4jChunkSearcher
    from tests.contracts.chunk_search_contract import check_chunk_search_contract

    check_chunk_search_contract(Neo4jChunkSearcher(driver), Neo4jDocStore(driver))


def test_neo4j_vector_index_is_rebuilt_when_the_dimension_changes(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_search import Neo4jChunkSearcher

    searcher = Neo4jChunkSearcher(driver)
    searcher.reset_all()
    searcher.ensure_index(8)
    searcher.ensure_index(8)
    searcher.ensure_index(16)
    rows = driver.execute_query("SHOW INDEXES YIELD name, options WHERE name = 'chunk_vec' RETURN options").records
    assert rows[0]["options"]["indexConfig"]["vector.dimensions"] == 16
    searcher.reset_all()


def test_neo4j_vector_search_says_so_when_the_model_changed_and_the_chunks_were_not_embedded_again(
    driver: Driver,
) -> None:
    from kg_poc.adapters.neo4j_search import Neo4jChunkSearcher
    from kg_poc.config import ConfigError
    from kg_poc.docint.search.model import SearchFilter

    searcher = Neo4jChunkSearcher(driver)
    searcher.reset_all()
    searcher.ensure_index(8)
    with pytest.raises(ConfigError, match=r"holds 8-number vectors.*gives 384.*docs index"):
        searcher.vector_hits(tuple([0.1] * 384), 3, SearchFilter())
    assert searcher.vector_hits(tuple([0.1] * 8), 3, SearchFilter()) == []
    searcher.reset_all()


def test_neo4j_doc_store_finds_a_broken_corpus_and_reset_removes_its_schema(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_docint import Neo4jDocStore
    from tests.contracts.docstore_contract import sample_build

    store = Neo4jDocStore(driver)
    store.reset_all()
    store.ensure_schema()
    store.write(sample_build())
    driver.execute_query("MATCH (c:Chunk {id: 'ACME-SUPPLY@1:c002'}) SET c.page = 0")
    driver.execute_query("MATCH ()-[r:NEXT]->(:Chunk {id: 'ACME-SUPPLY@1:c003'}) DELETE r")
    driver.execute_query("MATCH (t:Table) WITH t LIMIT 1 MATCH (c:Chunk)-[r:SUMMARIZES]->(t) DELETE r")
    problems = store.problems()
    assert "chunk ACME-SUPPLY@1:c002 has no page" in problems
    assert any("NEXT links" in p for p in problems)
    assert any("has no summary chunk" in p for p in problems)
    store.reset_all()
    names = {r["name"] for r in driver.execute_query("SHOW CONSTRAINTS YIELD name RETURN name").records}
    assert "chunk_id" not in names


def test_neo4j_read_only_runner_reads_counts_and_refuses_a_write(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_docint import Neo4jDocStore
    from kg_poc.adapters.neo4j_readonly import Neo4jReadOnlyRunner
    from kg_poc.docint.qa.ports import CypherError
    from tests.contracts.docstore_contract import sample_build

    store = Neo4jDocStore(driver)
    store.reset_all()
    store.ensure_schema()
    store.write(sample_build())
    runner = Neo4jReadOnlyRunner(driver)
    rows = runner.run("MATCH (d:Document) RETURN count(d) AS n LIMIT 1", {}, timeout_s=5, max_rows=10)
    assert rows == [{"n": 8}]
    assert len(runner.run("MATCH (d:Document) RETURN d.id AS id LIMIT 100", {}, timeout_s=5, max_rows=3)) == 3
    with pytest.raises(CypherError, match="read access mode"):
        runner.run("CREATE (:Intruder) RETURN 1 AS x", {}, timeout_s=5, max_rows=1)
    # the ways around a keyword check that CVE-2026-35402 used: a write inside a subquery and a write procedure
    for sneaky in ("CALL () { CREATE (:Intruder) } RETURN 1 AS x", "CALL db.createLabel('Intruder') RETURN 1 AS x"):
        with pytest.raises(CypherError):
            runner.run(sneaky, {}, timeout_s=5, max_rows=1)
    assert runner.run("MATCH (n:Intruder) RETURN count(n) AS n", {}, timeout_s=5, max_rows=1) == [{"n": 0}]
    store.reset_all()


def test_neo4j_community_store_meets_the_community_contract(driver: Driver) -> None:
    from kg_poc.adapters.neo4j_communities import Neo4jCommunityStore
    from tests.contracts.community_store_contract import check_community_store_contract

    driver.execute_query("MATCH (n:Entity) DETACH DELETE n")
    driver.execute_query("UNWIND ['e1', 'e2', 'e3', 'e4'] AS i CREATE (:Entity {id: i})")
    store = Neo4jCommunityStore(driver)
    check_community_store_contract(store, ("e1", "e2", "e3", "e4"))
    store.replace([])
    driver.execute_query("MATCH (n:Entity) DETACH DELETE n")


@pytest.mark.parametrize(("quantization", "floor"), [("none", 0.95), ("scalar", 0.9), ("binary", 0.85)])
def test_neo4j_vector_recall_per_quantization(driver: Driver, quantization: str, floor: float) -> None:
    import random

    from kg_poc.adapters.neo4j_docint import Neo4jDocStore
    from kg_poc.adapters.neo4j_search import Neo4jChunkSearcher
    from kg_poc.docint.search.recall import VectorRecall
    from tests.contracts.docstore_contract import sample_build

    docs = Neo4jDocStore(driver)
    docs.reset_all()
    docs.ensure_schema()
    docs.write(sample_build())
    driver.execute_query(
        "MATCH (c:Chunk) WITH c ORDER BY c.id LIMIT 1 UNWIND range(1, 600) AS i "
        "CREATE (n:Chunk) SET n = c {.*, id: c.id + ':synthetic' + toString(i)}"
    )
    ids = [r["id"] for r in driver.execute_query("MATCH (c:Chunk) RETURN c.id AS id ORDER BY id").records]
    rng = random.Random(7)  # noqa: S311 - reproducible test vectors, not a secret

    def unit(n: int) -> tuple[float, ...]:
        v = [rng.gauss(0.0, 1.0) for _ in range(n)]
        norm = sum(x * x for x in v) ** 0.5
        return tuple(x / norm for x in v)

    searcher = Neo4jChunkSearcher(driver, quantization=quantization)
    searcher.reset_all()
    searcher.ensure_index(64)
    searcher.store({cid: unit(64) for cid in ids})
    driver.execute_query("CALL db.awaitIndexes(120)")

    class Probe:
        name = "probe"
        dimensions = 64

        def embed(self, text: str) -> tuple[float, ...]:  # noqa: ARG002
            return unit(64)

    report = VectorRecall(Probe(), searcher, searcher).measure([f"q{i}" for i in range(30)], k=10)
    assert report.config["quantization"] == quantization
    print(f"{quantization}: mean recall@10 {report.mean:.3f}, lowest {report.lowest:.3f}")  # noqa: T201
    assert report.mean >= floor
    searcher.reset_all()
    docs.reset_all()
