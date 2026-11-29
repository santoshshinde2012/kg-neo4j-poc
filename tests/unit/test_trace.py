"""``ask --trace``: the recorded queries are the ones the driver ran, unchanged."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from kg_poc import presenters
from kg_poc.adapters.neo4j_trace import TracingDriver
from kg_poc.cli import main
from kg_poc.domain.trace import QueryTrace


class _Row:
    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data

    def data(self) -> dict[str, Any]:
        return self._data


class _Driver:
    closed = False

    def execute_query(self, query: str, *args: Any, **kwargs: Any) -> Any:
        self.seen = (query, args, kwargs)
        return SimpleNamespace(records=[_Row({"n": 1}), _Row({"n": 2})])

    def close(self) -> None:
        self.closed = True


def test_the_tracing_driver_records_statement_parameters_and_rows_and_passes_the_call_through() -> None:
    inner, trace = _Driver(), QueryTrace()
    driver = TracingDriver(inner, trace)  # type: ignore[arg-type]
    result = driver.execute_query("MATCH (n) RETURN n", rel="R0001", database_="neo4j")
    assert len(result.records) == 2
    assert inner.seen == ("MATCH (n) RETURN n", (), {"rel": "R0001", "database_": "neo4j"})
    [only] = trace.queries
    assert only.parameters == {"rel": "R0001"}
    assert only.rows == ({"n": 1}, {"n": 2})
    driver.close()
    assert inner.closed


def test_the_presenter_lists_each_query_with_its_parameters_and_rows() -> None:
    trace = QueryTrace()
    inner = _Driver()
    TracingDriver(inner, trace).execute_query("\n    MATCH (n)\n    RETURN n\n", rel="R0001")  # type: ignore[arg-type]
    text = presenters.query_trace(trace)
    assert text.splitlines() == [
        "Neo4j queries run for this question: 1",
        "",
        "[1]",
        "MATCH (n)",
        "RETURN n",
        'parameters: {"rel": "R0001"}',
        "rows: 2",
        '  {"n": 1}',
        '  {"n": 2}',
    ]


def test_trace_needs_neo4j(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "ask", "Which appliances can cook Bagel in Toast mode?", "--trace"]) == 1
    assert "cannot be used with --offline" in capsys.readouterr().err
