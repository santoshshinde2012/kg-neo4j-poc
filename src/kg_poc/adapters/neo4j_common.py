"""Neo4j connection helpers shared by the Neo4j adapters."""

from __future__ import annotations

from dataclasses import dataclass

from neo4j import Driver, GraphDatabase


@dataclass(frozen=True, slots=True)
class Neo4jSettings:
    uri: str
    user: str
    password: str
    database: str = "neo4j"


def open_driver(settings: Neo4jSettings) -> Driver:
    driver = GraphDatabase.driver(settings.uri, auth=(settings.user, settings.password))
    driver.verify_connectivity()
    return driver
