"""Community detection with the Leiden algorithm of Neo4j Graph Data Science.

The edges come from the community service (merged entities already joined to their canonical entity). They are
projected into an in-memory GDS graph over the stored ``Entity`` nodes, Leiden runs on it with a fixed seed and one
thread so the same graph gives the same groups, and the projection is dropped again. Nothing is written to the
database.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final, LiteralString

from neo4j import Driver
from neo4j.exceptions import ClientError

from kg_poc.config import ConfigError

GRAPH_NAME: Final = "kgpoc-communities"
SEED: Final = 42
MAX_LEVELS: Final = 10

_VERSION: Final[LiteralString] = "RETURN gds.version() AS version"
_HAS_LEIDEN: Final[LiteralString] = "SHOW PROCEDURES YIELD name WHERE name = 'gds.leiden.stream' RETURN count(*) AS n"
_DROP: Final[LiteralString] = "CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName"
_PROJECT: Final[LiteralString] = (
    "UNWIND $edges AS e MATCH (a:Entity {id: e.a}), (b:Entity {id: e.b}) "
    "WITH gds.graph.project($name, a, b, {relationshipProperties: {weight: e.weight}}, "
    "{undirectedRelationshipTypes: ['*']}) AS g RETURN g.nodeCount AS nodes, g.relationshipCount AS relationships"
)
_LEIDEN: Final[LiteralString] = (
    "CALL gds.leiden.stream($name, {randomSeed: $seed, concurrency: 1, maxLevels: $levels, "
    "relationshipWeightProperty: 'weight'}) YIELD nodeId, communityId "
    "RETURN gds.util.asNode(nodeId).id AS id, communityId ORDER BY id"
)
INSTALL_HINT: Final = (
    "Leiden needs Neo4j Graph Data Science. The bundled docker-compose.yml turns it on (NEO4J_PLUGINS="
    "'[\"graph-data-science\"]'); recreate the container with ./run.sh up. Without it, set KG_COMMUNITIES=louvain "
    "to use the plain-Python fallback."
)


class Neo4jLeidenDetector:
    """Finds communities with ``gds.leiden``. A missing library is reported, never replaced by another algorithm."""

    def __init__(self, driver: Driver, database: str = "neo4j") -> None:
        """Create the Leiden detector."""
        self._driver = driver
        self._db = database

    def _run(self, query: LiteralString, **params: Any) -> list[dict[str, Any]]:
        """Run one query and return its rows as dictionaries."""
        return [dict(r) for r in self._driver.execute_query(query, params, database_=self._db).records]

    def version(self) -> str:
        """The installed GDS version, or a ConfigError that says how to get it when Leiden is not available."""
        try:
            version = str(self._run(_VERSION)[0]["version"])
            has_leiden = self._run(_HAS_LEIDEN)[0]["n"] > 0
        except ClientError as exc:
            raise ConfigError(f"Neo4j Graph Data Science is not installed ({exc.code}). {INSTALL_HINT}") from exc
        if not has_leiden:
            raise ConfigError(f"Graph Data Science {version} has no gds.leiden. {INSTALL_HINT}")
        return version

    def detect(self, edges: Mapping[tuple[str, str], float]) -> list[set[str]]:
        """Groups of node ids from weighted undirected edges. Every node appears in exactly one group."""
        rows = [{"a": a, "b": b, "weight": float(w)} for (a, b), w in sorted(edges.items()) if a != b]
        if not rows:
            return []
        self.version()
        self._run(_DROP, name=GRAPH_NAME)
        try:
            self._run(_PROJECT, name=GRAPH_NAME, edges=rows)
            found = self._run(_LEIDEN, name=GRAPH_NAME, seed=SEED, levels=MAX_LEVELS)
        finally:
            self._run(_DROP, name=GRAPH_NAME)
        groups: dict[int, set[str]] = {}
        for r in found:
            groups.setdefault(int(r["communityId"]), set()).add(str(r["id"]))
        return sorted(groups.values(), key=sorted)
