"""The migration store for `./run.sh migrate-demo`: Neo4j through its own driver, or in memory over the app."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from kg_poc.adapters.neo4j_common import Neo4jSettings, open_driver
from kg_poc.adapters.neo4j_migration import Neo4jOntologyMigration
from kg_poc.composition import App
from kg_poc.config import Settings
from kg_poc.docint.graph.memory_store import InMemoryEntityStore
from kg_poc.docint.graph.migration import InMemoryMigration, MigrationStore


def open_migration(settings: Settings, app: App) -> tuple[MigrationStore, Callable[[], None]]:
    """The migration store for the app's backend, and what closes it."""
    if settings.backend == "memory":
        store = cast("InMemoryEntityStore", app.docint.graph.writer)
        return InMemoryMigration(store, app.docint.store), lambda: None
    driver = open_driver(
        Neo4jSettings(
            settings.neo4j_uri,
            settings.neo4j_user,
            settings.neo4j_password,
            settings.neo4j_database,
            settings.neo4j_connect_timeout,
            settings.neo4j_connect_retries,
            settings.neo4j_retry_seconds,
            settings.neo4j_ca_file,
        )
    )
    migration = Neo4jOntologyMigration(driver, settings.neo4j_database)
    migration.ensure_schema()
    return migration, driver.close
