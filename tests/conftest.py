"""Fixtures shared by unit and integration tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from kg_poc.adapters.clock import FixedClock
from kg_poc.composition import App, build_app
from kg_poc.config import Settings


@pytest.fixture(autouse=True)
def _direct_readers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unit tests read documents in this process; the process guard has its own test."""
    monkeypatch.setenv("KG_READ_GUARD", "direct")


@pytest.fixture
def memory_app() -> Iterator[App]:
    with build_app(Settings(backend="memory", passage_store="memory-keyword"), FixedClock()) as app:
        yield app
