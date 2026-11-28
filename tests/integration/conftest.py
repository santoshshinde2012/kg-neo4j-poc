"""Integration fixtures: a dedicated Neo4j test container (docker compose service ``neo4j-test``)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from neo4j import Driver
from neo4j.exceptions import ServiceUnavailable

from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.neo4j_common import Neo4jSettings, open_driver
from kg_poc.composition import App, build_app
from kg_poc.config import Settings

pytestmark = pytest.mark.integration


def integration_settings() -> Settings:
    return Settings(
        backend="neo4j",
        passage_store="neo4j-fulltext",
        neo4j_uri=os.environ.get("NEO4J_TEST_URI", "bolt://localhost:17688"),
        neo4j_password=os.environ.get("NEO4J_TEST_PASSWORD")
        or os.environ.get("NEO4J_PASSWORD")
        or Settings().neo4j_password,
    )


@pytest.fixture(scope="session")
def settings() -> Settings:
    return integration_settings()


@pytest.fixture(scope="session")
def driver(settings: Settings) -> Iterator[Driver]:
    try:
        d = open_driver(Neo4jSettings(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password))
    except (ServiceUnavailable, OSError) as exc:
        pytest.fail(
            f"Neo4j test container not reachable at {settings.neo4j_uri}: {exc}. "
            "Run ./run.sh integration (it starts the container)."
        )
    yield d
    d.close()


@pytest.fixture
def neo4j_app(settings: Settings, driver: Driver) -> Iterator[App]:
    del driver  # depends on the reachability check only
    with build_app(settings, FixedClock()) as app:
        app.reset()
        app.releases.ensure_schema()
        yield app


@pytest.fixture
def file_store_app(settings: Settings, driver: Driver, tmp_path: Path) -> Iterator[App]:
    del driver
    with build_app(replace(settings, passage_store="file-vector", state_dir=tmp_path), FixedClock()) as app:
        app.reset()
        app.releases.ensure_schema()
        yield app
