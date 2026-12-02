"""Plan regression: every query the answer path runs on Neo4j is planned with EXPLAIN and checked for index use.

The golden questions are asked through a tracing driver, so the test sees the queries the application really runs
(not copies). Each distinct query is planned with its own parameters. No query may scan every node, join a whole
label scan in a Cartesian product, or scan every mention to find a few; a lookup by id must start from an index.
Reading a whole label on purpose (loading the entity graph to resolve it) is allowed. A plan that changes after
a schema or Cypher upgrade fails here before it is slow in use.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import pytest
from neo4j import Driver

from kg_poc.adapters.clock import FixedClock
from kg_poc.composition import build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.domain.trace import QueryTrace
from tests.helpers import ANALYST, ROOT

pytestmark = pytest.mark.integration


def _nodes(plan: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield plan
    for child in plan.get("children", []):
        yield from _nodes(child)


def _operator(node: dict[str, Any]) -> str:
    return str(node.get("operatorType", "")).split("@")[0]


def _scans(node: dict[str, Any]) -> list[str]:
    """The labels scanned whole anywhere under this plan node."""
    return [str(n.get("args", {}).get("Details", "")) for n in _nodes(node) if _operator(n) == "NodeByLabelScan"]


def _explain(query: str) -> str:
    return f"EXPLAIN {query}"  # also valid before a CYPHER 25 prefix


def test_the_answer_path_queries_use_indexes(settings: Settings, driver: Driver) -> None:
    trace = QueryTrace()
    with build_app(settings, FixedClock(), trace=trace) as app:
        app.reset()
        d = app.docint
        d.store.ensure_schema()
        d.store.write(d.pipeline.build(entries_from_folder(ROOT / "data" / "docint" / "corpus")))
        d.search.indexer.index_all()
        d.graph.writer.ensure_schema()
        d.graph.service.build()
        d.graph.communities.refresh()
        trace.queries.clear()  # only the answer path from here on
        qa_eval.run(d.ops.evaluator, qa_eval.load(ROOT / "data" / "docint" / "gold" / "answers.json"), ANALYST)
    distinct = {str(getattr(q.statement, "text", q.statement)): q.parameters for q in trace.queries}
    assert len(distinct) >= 5, "the golden run should reach the store through several queries"
    findings: dict[str, set[str]] = {}
    problems: list[str] = []
    for query, parameters in distinct.items():
        summary = driver.execute_query(_explain(query), parameters).summary
        assert summary.plan is not None, query
        plan = summary.plan
        findings[query] = {_operator(n) for n in _nodes(plan)}
        short = " ".join(query.split())[:160]
        if "AllNodesScan" in findings[query]:
            problems.append(f"scans every node: {short}")
        for node in _nodes(plan):
            if _operator(node) == "CartesianProduct" and _scans(node):
                problems.append(f"Cartesian product over a label scan {_scans(node)}: {short}")
        if re.search(r"\b[mv]\.(entity_id|chunk_id) (IN|=) ", query) and any(":Mention" in d for d in _scans(plan)):
            problems.append(f"scans every mention to find some: {short}")
    assert not problems, problems
    lookups = [q for q in findings if "{id: $" in q or "id IN $" in q]
    for query in lookups:
        assert any("Seek" in op or "IndexSearch" in op for op in findings[query]), (query, findings[query])
    driver.execute_query("MATCH (n) DETACH DELETE n")
