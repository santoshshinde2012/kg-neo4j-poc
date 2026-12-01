"""Count what a Neo4j Browser view draws: the nodes by label and the relationships by type, from the same Cypher.
A table view has no nodes, so it gets the number of rows it returns.

Each picture of the graph in the docs has a table made by this script from the query file named under it, so the
numbers beside a picture are the numbers in the picture.

    uv run python scripts/view_counts.py examples/one-pdf/queries/view-whole-graph.cypher
"""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from kg_poc.config import Settings


def collect(values: Iterable[Any]) -> tuple[Counter[str], Counter[str]]:
    """Nodes by first label and relationships by type, each counted once, from the values a query returned."""
    nodes: dict[str, str] = {}
    relationships: dict[str, str] = {}

    def visit(value: Any) -> None:
        if isinstance(value, list | tuple):
            for item in value:
                visit(item)
        elif hasattr(value, "nodes") and hasattr(value, "relationships"):  # a path
            visit(list(value.nodes))
            visit(list(value.relationships))
        elif hasattr(value, "labels"):
            labels = sorted(value.labels)
            nodes[value.element_id] = labels[0] if labels else "(no label)"
        elif hasattr(value, "type") and hasattr(value, "start_node"):
            relationships[value.element_id] = value.type

    for value in values:
        visit(value)
    return Counter(nodes.values()), Counter(relationships.values())


def table(nodes: Counter[str], relationships: Counter[str]) -> str:
    """The two counts as plain text, widest first."""
    width = max([len(k) for k in [*nodes, *relationships]] + [12])
    lines = [f"Nodes drawn: {sum(nodes.values())}"]
    lines += [f"  {label.ljust(width)}  {n:>3}" for label, n in sorted(nodes.items(), key=lambda kv: (-kv[1], kv[0]))]
    lines.append(f"Relationships drawn: {sum(relationships.values())}")
    lines += [
        f"  {kind.ljust(width)}  {n:>3}" for kind, n in sorted(relationships.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    return "\n".join(lines)


def run(cypher: str, settings: Settings) -> str:
    """The counts of what a query draws; a query that returns plain rows (a table view) gets its row count instead."""
    from neo4j import GraphDatabase  # noqa: PLC0415

    with GraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password), notifications_min_severity="OFF"
    ) as driver:
        records = driver.execute_query(cypher, database_=settings.neo4j_database).records
    nodes, relationships = collect(value for record in records for value in record.values())
    if not nodes and not relationships:
        return f"Rows returned: {len(records)}"
    return table(nodes, relationships)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    print(run(Path(args[0]).read_text(encoding="utf-8").strip().rstrip(";"), Settings.from_env()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
