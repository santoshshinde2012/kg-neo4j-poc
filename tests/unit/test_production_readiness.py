"""Production-readiness behavior that needs no Docker: config validation, logging, driver handling, input checks,
exit codes, health, failed-build clean-up, and the rule that Cypher is only ever parameterized."""

from __future__ import annotations

import ast
import json
import logging
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from neo4j.exceptions import AuthError, ServiceUnavailable

from kg_poc.adapters import neo4j_common
from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.docint import ollama_http
from kg_poc.adapters.memory_graph import InMemoryGraphStore
from kg_poc.cli import main
from kg_poc.composition import App, build_app
from kg_poc.config import DEV_PASSWORD, ConfigError, Settings
from kg_poc.domain.health import HealthItem, is_ready
from kg_poc.domain.model import GraphBatch
from kg_poc.domain.release import ReleaseStatus
from kg_poc.logging_config import configure_logging
from tests.helpers import V1

SRC = Path(__file__).resolve().parents[2] / "src" / "kg_poc"


# --- configuration ---------------------------------------------------------------------------------------------


def test_defaults_are_valid_for_a_local_neo4j() -> None:
    assert Settings.from_env({}).problems() == []


def test_the_development_password_is_refused_for_a_remote_neo4j() -> None:
    with pytest.raises(ConfigError, match="development default"):
        Settings.from_env({"NEO4J_URI": "bolt+s://db.example.com:7687"})
    ok = Settings.from_env({"NEO4J_URI": "bolt+s://db.example.com:7687", "NEO4J_PASSWORD": "a-real-secret-123"})
    assert ok.neo4j_uri.startswith("bolt+s://")


def test_every_problem_is_reported_in_one_error() -> None:
    env = {
        "KG_BACKEND": "postgres",
        "KG_LOG_LEVEL": "LOUD",
        "NEO4J_URI": "http://localhost:7474",
        "NEO4J_PASSWORD": "short",
        "NEO4J_CONNECT_TIMEOUT": "soon",
    }
    with pytest.raises(ConfigError) as caught:
        Settings.from_env(env)
    message = str(caught.value)
    for fragment in ("KG_BACKEND", "KG_LOG_LEVEL", "NEO4J_URI", "NEO4J_PASSWORD", "NEO4J_CONNECT_TIMEOUT"):
        assert fragment in message


def test_memory_backend_ignores_neo4j_settings_but_not_a_neo4j_passage_store() -> None:
    assert Settings.from_env({"KG_BACKEND": "memory", "NEO4J_PASSWORD": "x"}).problems() == []
    with pytest.raises(ConfigError, match="needs KG_BACKEND=neo4j"):
        Settings.from_env({"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "neo4j-fulltext"})


def test_a_process_local_passage_store_is_refused_with_a_neo4j_graph() -> None:
    with pytest.raises(ConfigError, match="lives for one process"):
        Settings.from_env({"KG_PASSAGE_STORE": "memory-vector"})
    assert Settings.from_env({"KG_PASSAGE_STORE": "file-vector"}).problems() == []


def test_build_app_refuses_invalid_settings_before_connecting() -> None:
    with pytest.raises(ConfigError):
        build_app(Settings(neo4j_uri="not a uri"))


# --- driver handling -------------------------------------------------------------------------------------------


class FakeDriver:
    def __init__(self, failures: list[Exception]) -> None:
        self.failures = failures
        self.closed = False
        self.attempts = 0

    def verify_connectivity(self) -> None:
        self.attempts += 1
        if self.failures:
            raise self.failures.pop(0)

    def close(self) -> None:
        self.closed = True


def _fake_driver(monkeypatch: pytest.MonkeyPatch, driver: FakeDriver) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    def factory(uri: str, **kwargs: Any) -> FakeDriver:
        seen.update(uri=uri, **kwargs)
        return driver

    monkeypatch.setattr("kg_poc.adapters.neo4j_common.GraphDatabase.driver", factory)
    return seen


def test_driver_is_opened_with_timeouts_and_a_transaction_retry_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake_driver(monkeypatch, FakeDriver([]))
    settings = neo4j_common.Neo4jSettings("bolt://localhost:1", "neo4j", "pw", connect_timeout=4.0, retry_seconds=9.0)
    neo4j_common.open_driver(settings)
    assert seen["connection_timeout"] == 4.0
    assert seen["max_transaction_retry_time"] == 9.0
    assert seen["connection_acquisition_timeout"] == neo4j_common.ACQUISITION_TIMEOUT_S
    assert seen["max_connection_lifetime"] == neo4j_common.MAX_CONNECTION_LIFETIME_S


def test_a_starting_server_is_retried_with_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = FakeDriver([ServiceUnavailable("starting"), ServiceUnavailable("starting")])
    _fake_driver(monkeypatch, driver)
    pauses: list[float] = []
    result = neo4j_common.open_driver(neo4j_common.Neo4jSettings("bolt://localhost:1", "neo4j", "pw"), pauses.append)
    assert cast(object, result) is driver
    assert driver.attempts == 3
    assert pauses == [0.5, 1.0]
    assert not driver.closed


def test_a_server_that_never_answers_fails_and_closes_the_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = FakeDriver([ServiceUnavailable("down")] * 5)
    _fake_driver(monkeypatch, driver)
    settings = neo4j_common.Neo4jSettings("bolt://localhost:1", "neo4j", "pw", connect_retries=2)
    with pytest.raises(ServiceUnavailable):
        neo4j_common.open_driver(settings, lambda _s: None)
    assert driver.attempts == 2
    assert driver.closed


def test_a_wrong_password_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = FakeDriver([AuthError("bad credentials")])
    _fake_driver(monkeypatch, driver)
    with pytest.raises(AuthError):
        neo4j_common.open_driver(neo4j_common.Neo4jSettings("bolt://localhost:1", "neo4j", "pw"), lambda _s: None)
    assert driver.attempts == 1
    assert driver.closed


def test_the_driver_is_closed_when_wiring_fails_after_it_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = FakeDriver([])
    monkeypatch.setattr("kg_poc.composition.open_driver", lambda _s: driver)
    with pytest.raises(ValueError, match="unknown passage store"):
        build_app(Settings(passage_store="no-such-store"))
    assert driver.closed


# --- exit codes and input validation ---------------------------------------------------------------------------


def test_a_bad_environment_exits_2_with_every_problem(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("KG_BACKEND", "nope")
    monkeypatch.setenv("NEO4J_CONNECT_RETRIES", "x")
    assert main(["release", "list"]) == 2
    err = capsys.readouterr().err
    assert "KG_BACKEND" in err
    assert "NEO4J_CONNECT_RETRIES" in err


def test_unreachable_neo4j_exits_2_with_the_uri(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(_settings: Settings, *_a: object, **_k: object) -> App:
        raise ServiceUnavailable("refused")

    monkeypatch.setattr("kg_poc.cli.build_app", refuse)
    monkeypatch.setenv("NEO4J_URI", "bolt://localhost:9")
    assert main(["release", "list"]) == 2
    assert "bolt://localhost:9" in capsys.readouterr().err


def test_a_wrong_password_exits_2_without_echoing_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def deny(_settings: Settings, *_a: object, **_k: object) -> App:
        raise AuthError("unauthorized secret-value")

    monkeypatch.setattr("kg_poc.cli.build_app", deny)
    assert main(["release", "list"]) == 2
    err = capsys.readouterr().err
    assert "NEO4J_PASSWORD" in err
    assert "secret-value" not in err


def test_an_unexpected_failure_exits_1_with_one_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(_settings: Settings, *_a: object, **_k: object) -> App:
        raise RuntimeError("kaboom")

    monkeypatch.setattr("kg_poc.cli.build_app", boom)
    assert main(["--offline", "release", "list"]) == 1
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert "kaboom" in err
    assert "--log-level DEBUG" in err


@pytest.mark.parametrize(
    "argv",
    [
        ["ask", ""],
        ["ask", "x" * 501],
        ["ask", "line\x00break"],
        ["ask", "ok?", "--region", "x" * 101],
        ["ask", "ok?", "--release", "latest"],
        ["ask", "ok?", "--release", "R1; MATCH (n) DETACH DELETE n"],
        ["release", "switch", "../R0001"],
        ["release", "discard", "r0001"],
        ["seed", "../../no-such-dataset-folder"],
        ["release", "build", "v1; DROP"],
    ],
)
def test_bad_input_is_rejected_before_anything_runs(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        main(["--offline", *argv])
    assert caught.value.code == 2
    assert "error:" in capsys.readouterr().err


def test_hostile_text_is_data_not_syntax(capsys: pytest.CaptureFixture[str]) -> None:
    hostile = 'Chicken wings" OR * ) MATCH (n) DETACH DELETE n // in Convection mode?'
    assert main(["--offline", "ask", hostile, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"]


# --- logging ---------------------------------------------------------------------------------------------------


def test_logs_go_to_stderr_as_text_or_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", "json")
    logging.getLogger("kg_poc.test").info("hello %s", "world")
    configure_logging("INFO", "json")  # a second call must not duplicate the line
    captured = capsys.readouterr()
    assert captured.out == ""
    lines = [json.loads(line) for line in captured.err.splitlines()]
    assert len(lines) == 1
    assert lines[0]["level"] == "INFO"
    assert lines[0]["message"] == "hello world"
    configure_logging("WARNING", "text")
    logging.getLogger("kg_poc.test").info("quiet")
    assert capsys.readouterr().err == ""


def test_pypdf_warnings_about_a_damaged_file_stay_quiet_unless_debug_is_asked_for() -> None:
    configure_logging("WARNING", "text")
    assert logging.getLogger("pypdf").level == logging.ERROR
    configure_logging("DEBUG", "text")
    assert logging.getLogger("pypdf").level == logging.DEBUG
    configure_logging("WARNING", "text")


def test_the_cli_log_level_flag_shows_release_steps(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "--log-level", "INFO", "seed", "v1"]) == 0
    err = capsys.readouterr().err
    assert "registered R0001" in err
    assert "activated R0001" in err
    configure_logging("WARNING", "text")


def test_secrets_never_reach_the_logs(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "--log-level", "DEBUG", "seed", "v1"]) == 0
    captured = capsys.readouterr()
    assert DEV_PASSWORD not in captured.err + captured.out
    configure_logging("WARNING", "text")


# --- health ----------------------------------------------------------------------------------------------------


def test_health_is_not_ready_without_an_active_release(memory_app: App) -> None:
    items = memory_app.health.check()
    assert not is_ready(items)
    assert [i.name for i in items] == ["server", "active-release"]


def test_health_is_ready_after_a_release_is_active(memory_app: App) -> None:
    memory_app.releases.publish(V1)
    assert is_ready(memory_app.health.check())


def test_health_command_exit_codes_and_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "health"]) == 1
    assert "NOT ready" in capsys.readouterr().out
    assert main(["--offline", "health", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["ready"] is False
    assert {c["name"] for c in data["checks"]} == {"server", "active-release"}


def test_an_empty_probe_is_never_ready() -> None:
    assert not is_ready([])
    assert not is_ready([HealthItem("a", True, ""), HealthItem("b", False, "")])


# --- a failed build leaves nothing usable ----------------------------------------------------------------------


class ExplodingGraph(InMemoryGraphStore):
    def write(self, release_id: str, batch: GraphBatch) -> None:
        super().write(release_id, batch)
        raise ServiceUnavailable("connection lost mid-write")


def test_a_build_that_stops_half_way_is_marked_failed_and_cleaned(memory_app: App) -> None:
    graph = ExplodingGraph()
    memory_app.releases._candidates._graph_writer = graph
    with pytest.raises(ServiceUnavailable):
        memory_app.releases.build_candidate(V1)
    record = memory_app.registry.get("R0001")
    assert record is not None
    assert record.status is ReleaseStatus.FAILED
    assert not graph.has_release("R0001")
    with pytest.raises(Exception, match="only a validated release"):
        memory_app.releases.switch("R0001")


def test_a_second_seed_is_a_new_immutable_release_and_the_first_still_answers() -> None:
    with build_app(Settings(backend="memory", passage_store="memory-keyword"), FixedClock()) as app:
        first = app.releases.publish(V1)
        second = app.releases.publish(V1)
        assert (first.manifest.release_id, second.manifest.release_id) == ("R0001", "R0002")
        assert second.previous == "R0001"
        assert first.manifest.documents == second.manifest.documents
        assert first.manifest.counts == second.manifest.counts


# --- Cypher is only ever parameterized -------------------------------------------------------------------------

_RUNNERS = {"run", "execute_query", "execute_write", "execute_read"}


def test_no_query_is_built_from_strings() -> None:
    """Every query passed to the driver is a module constant (typed LiteralString) or a string literal, never an
    f-string, a concatenation, a format call or a variable computed at run time."""
    offenders: list[str] = []
    for path in sorted((SRC / "adapters").glob("neo4j_*.py")):
        if path.name == "neo4j_readonly.py":
            continue  # runs text-to-Cypher only after CypherGuard has checked it; tested in test_docint_qa.py
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            if node.func.attr not in _RUNNERS or not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Name) and (first.id.isupper() or first.id.startswith("_")):
                continue
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                continue  # a literal statement
            if (
                isinstance(first, ast.Subscript)
                and isinstance(first.value, ast.Name)
                and first.value.id.startswith("_")
                and first.value.id.isupper()
            ):
                continue  # a lookup in a module-level table of constants
            if isinstance(first, ast.Attribute):  # a bound transaction function, e.g. self._write_tx
                continue
            if isinstance(first, ast.Name) and first.id in {"query", "statement"}:
                continue  # a LiteralString parameter or loop variable over SCHEMA constants
            offenders.append(f"{path.name}:{node.lineno} {ast.unparse(first)}")
    assert not offenders, offenders


def test_no_adapter_formats_cypher_text() -> None:
    for path in sorted((SRC / "adapters").glob("neo4j_*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.JoinedStr):
                rendered = ast.unparse(node)
                assert not any(k in rendered for k in ("MATCH", "MERGE", "CREATE", "RETURN", "DELETE")), (
                    f"{path.name}:{node.lineno} builds Cypher with an f-string"
                )


# --- calls to the model service ----------------------------------------------------------------------------------


class _Reply:
    """A stand-in for the object `urlopen` returns."""

    def __init__(self, payload: object) -> None:
        self._payload = json.dumps(payload).encode()

    def __enter__(self) -> _Reply:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self, *_: object) -> bytes:
        return self._payload


def _http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("http://localhost:11434/api", code, "failed", None, None)  # type: ignore[arg-type]


def _scripted_urlopen(monkeypatch: pytest.MonkeyPatch, steps: list[object]) -> dict[str, object]:
    seen: dict[str, object] = {"calls": 0, "pauses": []}

    def urlopen(_request: object, timeout: float) -> _Reply:
        seen["calls"] = int(str(seen["calls"])) + 1
        seen["timeout"] = timeout
        step = steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return _Reply(step)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(ollama_http, "_sleep", cast("list[float]", seen["pauses"]).append)
    return seen


def test_a_model_call_that_fails_to_connect_is_tried_again_with_a_doubling_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = _scripted_urlopen(monkeypatch, [urllib.error.URLError("refused"), TimeoutError(), {"ok": True}])
    ollama_http.configure(timeout=7.0, retries=2, first_wait=0.5)
    try:
        assert ollama_http.http_post("http://localhost:11434/api", {}) == {"ok": True}
    finally:
        ollama_http.configure(ollama_http.DEFAULT_TIMEOUT_S, ollama_http.DEFAULT_RETRIES)
    assert seen["calls"] == 3
    assert seen["timeout"] == 7.0
    assert seen["pauses"] == [0.5, 1.0]


def test_a_model_call_gives_up_after_the_retries_and_raises_the_last_error(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _scripted_urlopen(monkeypatch, [_http_error(503), _http_error(503), _http_error(500)])
    ollama_http.configure(timeout=5.0, retries=2, first_wait=0.1)
    try:
        with pytest.raises(urllib.error.HTTPError) as caught:
            ollama_http.http_post("http://localhost:11434/api", {})
    finally:
        ollama_http.configure(ollama_http.DEFAULT_TIMEOUT_S, ollama_http.DEFAULT_RETRIES)
    assert caught.value.code == 500
    assert seen["calls"] == 3


def test_a_rejected_model_request_is_not_repeated(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _scripted_urlopen(monkeypatch, [_http_error(400), {"ok": True}])
    with pytest.raises(urllib.error.HTTPError):
        ollama_http.http_post("http://localhost:11434/api", {})
    assert seen["calls"] == 1
    assert seen["pauses"] == []


def test_zero_retries_means_one_try(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _scripted_urlopen(monkeypatch, [urllib.error.URLError("refused"), {"ok": True}])
    ollama_http.configure(timeout=5.0, retries=0)
    try:
        with pytest.raises(urllib.error.URLError):
            ollama_http.http_post("http://localhost:11434/api", {})
    finally:
        ollama_http.configure(ollama_http.DEFAULT_TIMEOUT_S, ollama_http.DEFAULT_RETRIES)
    assert seen["calls"] == 1


def test_the_model_call_limits_are_settings_with_checks() -> None:
    base = {"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword"}
    settings = Settings.from_env({**base, "KG_OLLAMA_TIMEOUT": "30", "KG_OLLAMA_RETRIES": "5"})
    assert (settings.ollama_timeout, settings.ollama_retries) == (30.0, 5)
    assert Settings.from_env(base).ollama_retries == ollama_http.DEFAULT_RETRIES
    with pytest.raises(ConfigError) as caught:
        Settings.from_env({**base, "KG_OLLAMA_TIMEOUT": "0", "KG_OLLAMA_RETRIES": "-1"})
    assert "KG_OLLAMA_TIMEOUT" in str(caught.value)
    assert "KG_OLLAMA_RETRIES" in str(caught.value)


def test_build_app_applies_the_model_call_limits() -> None:
    settings = replace(
        Settings(backend="memory", passage_store="memory-keyword"), ollama_timeout=12.0, ollama_retries=4
    )
    try:
        with build_app(settings):
            assert ollama_http.policy().timeout == 12.0
            assert ollama_http.policy().retries == 4
    finally:
        ollama_http.configure(ollama_http.DEFAULT_TIMEOUT_S, ollama_http.DEFAULT_RETRIES)


def test_the_password_is_not_in_the_text_form_of_the_settings() -> None:
    settings = replace(Settings(), neo4j_password="a-very-secret-value")
    assert "a-very-secret-value" not in repr(settings)
    assert "a-very-secret-value" not in str(settings)
