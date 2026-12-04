"""The answering processes' driver: every query a read, ``execute_write`` refused (KG_NEO4J_READ_ONLY)."""

from __future__ import annotations

from typing import Any

import pytest
from neo4j import READ_ACCESS, WRITE_ACCESS, RoutingControl

from kg_poc import composition
from kg_poc.adapters.neo4j_readonly import ReadOnlyDriver, ReadOnlyError, ReadOnlySession
from kg_poc.config import Settings


class FakeSession:
    def __init__(self) -> None:
        self.closed = False
        self.ran: list[str] = []

    def run(self, query: str) -> str:
        self.ran.append(query)
        return "rows"

    def close(self) -> None:
        self.closed = True


class FakeDriver:
    def __init__(self) -> None:
        self.queries: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []
        self.session_obj = FakeSession()
        self.closed = False

    def execute_query(self, query: str, *args: Any, **kwargs: Any) -> str:
        self.queries.append({"query": query, "args": args, **kwargs})
        return "result"

    def session(self, **config: Any) -> FakeSession:
        self.sessions.append(config)
        return self.session_obj

    def close(self) -> None:
        self.closed = True


def test_every_query_is_routed_as_a_read_even_when_a_write_was_asked() -> None:
    fake = FakeDriver()
    ro = ReadOnlyDriver(fake)  # type: ignore[arg-type]
    assert ro.execute_query("MATCH (n) RETURN n", database_="neo4j") == "result"
    ro.execute_query("CREATE (n)", routing_=RoutingControl.WRITE)
    assert [q["routing_"] for q in fake.queries] == [RoutingControl.READ, RoutingControl.READ]
    assert fake.queries[0]["database_"] == "neo4j"


def test_sessions_open_in_read_access_mode_and_refuse_execute_write() -> None:
    fake = FakeDriver()
    ro = ReadOnlyDriver(fake)  # type: ignore[arg-type]
    with ro.session(database="neo4j", default_access_mode=WRITE_ACCESS) as session:
        assert isinstance(session, ReadOnlySession)
        assert session.run("MATCH (n) RETURN n") == "rows"
        with pytest.raises(ReadOnlyError, match="never writes"):
            session.execute_write(lambda tx: tx)
    assert fake.sessions == [{"database": "neo4j", "default_access_mode": READ_ACCESS}]
    assert fake.session_obj.closed
    ro.close()
    assert fake.closed


def test_the_setting_is_read_from_the_environment() -> None:
    assert Settings.from_env({"KG_NEO4J_READ_ONLY": "1"}).neo4j_read_only
    assert Settings.from_env({"KG_NEO4J_READ_ONLY": "true"}).neo4j_read_only
    assert not Settings.from_env({}).neo4j_read_only
    assert not Settings.from_env({"KG_NEO4J_READ_ONLY": "0"}).neo4j_read_only


@pytest.mark.parametrize("read_only", [True, False])
def test_the_app_wraps_its_driver_only_when_read_only(monkeypatch: pytest.MonkeyPatch, read_only: bool) -> None:
    fake = FakeDriver()
    seen: list[Any] = []

    def wire(_settings: Settings, driver: Any, *_rest: Any) -> Any:
        seen.append(driver)
        return None

    monkeypatch.setattr(composition, "open_driver", lambda _settings: fake)
    monkeypatch.setattr(composition, "_wire", wire)
    composition.build_app(Settings(neo4j_read_only=read_only))
    assert isinstance(seen[0], ReadOnlyDriver) is read_only
