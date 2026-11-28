"""Fixtures shared by unit and integration tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from kg_poc.adapters.clock import FixedClock
from kg_poc.composition import App, build_app
from kg_poc.config import Settings


@pytest.fixture
def memory_app() -> Iterator[App]:
    with build_app(Settings(backend="memory", passage_store="memory-keyword"), FixedClock()) as app:
        yield app
