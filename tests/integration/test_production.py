"""Operational behavior against a real Neo4j: idempotent schema, repeatable writes, health, failure handling."""

from __future__ import annotations

import time
from dataclasses import replace

import pytest
from neo4j import Driver
from neo4j.exceptions import AuthError, ServiceUnavailable

from kg_poc.adapters.neo4j_common import Neo4jSettings, open_driver
from kg_poc.composition import App
from kg_poc.config import Settings
from kg_poc.domain.health import is_ready
from kg_poc.domain.release import ReleaseStatus
from tests.helpers import V1

pytestmark = pytest.mark.integration


def _count(driver: Driver, query: str) -> int:
    return int(driver.execute_query(query).records[0]["n"])


def test_schema_creation_is_idempotent(neo4j_app: App, driver: Driver) -> None:
    before = (
        _count(driver, "SHOW CONSTRAINTS YIELD name RETURN count(name) AS n"),
        _count(driver, "SHOW INDEXES YIELD name RETURN count(name) AS n"),
    )
    for _ in range(3):
        neo4j_app.releases.ensure_schema()
    after = (
        _count(driver, "SHOW CONSTRAINTS YIELD name RETURN count(name) AS n"),
        _count(driver, "SHOW INDEXES YIELD name RETURN count(name) AS n"),
    )
    assert before == after


def test_health_is_not_ready_before_a_release_and_ready_after(neo4j_app: App) -> None:
    items = {i.name: i for i in neo4j_app.health.check()}
    assert items["server"].ok
    assert items["database"].ok
    assert items["schema"].ok
    assert not items["active-release"].ok
    assert not is_ready(list(items.values()))
    neo4j_app.releases.publish(V1)
    after = neo4j_app.health.check()
    assert is_ready(after), after
    assert "complete" in next(i for i in after if i.name == "active-release").detail


def test_repeating_a_graph_write_does_not_duplicate_anything(neo4j_app: App, driver: Driver) -> None:
    result = neo4j_app.releases.publish(V1)
    release_id = result.manifest.release_id
    count = "MATCH (n) WHERE n.release_id = 'R0001' RETURN count(n) AS n"
    relationships = "MATCH ({release_id: 'R0001'})-[r]->() RETURN count(r) AS n"
    before = (_count(driver, count), _count(driver, relationships))
    for _ in range(2):  # what a retried transaction would do
        neo4j_app.releases._candidates._graph_writer.write(release_id, result.build.batch)
        neo4j_app.releases._candidates._passage_writer.write(release_id, result.build.passages)
    assert (_count(driver, count), _count(driver, relationships)) == before


def test_seeding_twice_creates_two_immutable_releases(neo4j_app: App) -> None:
    first = neo4j_app.releases.publish(V1)
    second = neo4j_app.releases.publish(V1)
    assert (first.manifest.release_id, second.manifest.release_id) == ("R0001", "R0002")
    assert first.manifest.counts == second.manifest.counts
    records = {r.manifest.release_id: r.status for r in neo4j_app.registry.list_releases()}
    assert records == {"R0001": ReleaseStatus.RETIRED, "R0002": ReleaseStatus.ACTIVE}


def test_a_failing_passage_write_leaves_a_failed_release_and_no_graph(neo4j_app: App) -> None:
    class Broken:
        def __init__(self, inner: object) -> None:
            self._inner = inner

        def write(self, *_a: object) -> None:
            raise ServiceUnavailable("connection lost mid-write")

        def __getattr__(self, name: str) -> object:
            return getattr(self._inner, name)

    manager = neo4j_app.releases
    candidates = manager._candidates
    real_passages = candidates._passage_writer
    candidates._passage_writer = Broken(real_passages)  # type: ignore[assignment]
    with pytest.raises(ServiceUnavailable):
        manager.build_candidate(V1)
    candidates._passage_writer = real_passages
    record = neo4j_app.registry.get("R0001")
    assert record is not None
    assert record.status is ReleaseStatus.FAILED
    assert not manager._switcher._graph_reader.has_release("R0001")
    assert neo4j_app.registry.active() is None


def test_closing_a_driver_twice_is_harmless(settings: Settings) -> None:
    d = open_driver(Neo4jSettings(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password))
    d.close()
    d.close()


def test_a_wrong_password_fails_at_once_without_retries(settings: Settings) -> None:
    started = time.monotonic()
    with pytest.raises(AuthError):
        open_driver(Neo4jSettings(settings.neo4j_uri, settings.neo4j_user, "definitely-wrong-1", connect_retries=5))
    assert time.monotonic() - started < 5


def test_an_unreachable_server_fails_within_the_timeout_budget() -> None:
    started = time.monotonic()
    with pytest.raises(ServiceUnavailable):
        open_driver(
            Neo4jSettings("bolt://127.0.0.1:1", "neo4j", "irrelevant-pw", connect_timeout=1.0, connect_retries=2)
        )
    assert time.monotonic() - started < 10


def test_settings_used_by_integration_are_local(settings: Settings) -> None:
    assert replace(settings).problems() == []
