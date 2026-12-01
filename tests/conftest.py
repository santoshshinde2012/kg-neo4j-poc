"""Fixtures shared by unit and integration tests."""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import replace

import pytest

from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.docint.local_models import LocalModels
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.wiring.docint_models import ModelKit, model_kit_for
from tests.helpers import ANALYST


@pytest.fixture(autouse=True)
def _direct_readers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unit tests read documents in this process; the process guard has its own test."""
    monkeypatch.setenv("KG_READ_GUARD", "direct")
    # Tests must not depend on which tools the machine has (ClamAV, Tesseract); the real tools have their own tests.
    monkeypatch.setenv("KG_MALWARE_SCANNER", "signature")
    monkeypatch.setenv("KG_OCR", "none")
    monkeypatch.setattr("kg_poc.wiring.docint_ingest.clamav_ready", lambda: False)


@pytest.fixture(autouse=True)
def _offline_models(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests use the offline fallbacks, so results do not depend on which models this machine has downloaded.

    Tests marked ``models`` run the real local models, and ``KG_TEST_MODELS=local`` (set by ``./run.sh models test``)
    runs the golden and red-team sets with them.
    """
    if request.node.get_closest_marker("models") is not None or os.environ.get("KG_TEST_MODELS") == "local":
        monkeypatch.setenv("KG_MODELS", "local")
        return
    monkeypatch.setenv("KG_MODELS", "offline")

    def offline(settings: Settings, *rest: LocalModels) -> ModelKit:
        return model_kit_for(replace(settings, models="offline"), *rest)

    monkeypatch.setattr("kg_poc.composition.model_kit_for", offline)


@pytest.fixture(autouse=True)
def _analyst(monkeypatch: pytest.MonkeyPatch) -> None:
    """Commands read the corpus for a named person; tests are the analyst the sample files are labeled for."""
    monkeypatch.setenv("KG_USER", ANALYST.user)
    monkeypatch.setenv("KG_GROUPS", ",".join(sorted(ANALYST.groups)))


@pytest.fixture
def memory_app() -> Iterator[App]:
    with build_app(Settings(backend="memory", passage_store="memory-keyword"), FixedClock()) as app:
        yield app
