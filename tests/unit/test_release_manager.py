from __future__ import annotations

import pytest

from kg_poc.composition import App
from kg_poc.domain.release import ReleaseStatus
from kg_poc.release.faults import DropPassagesFault, StaleTemperatureFault, parse_fault
from kg_poc.release.manager import ReleaseError
from tests.helpers import V1, V2


def _status(app: App, rid: str) -> ReleaseStatus:
    record = app.registry.get(rid)
    assert record is not None
    return record.status


def test_publish_validates_then_switches(memory_app: App) -> None:
    result = memory_app.releases.publish(V1)
    assert result.validation.passed
    assert result.activated
    assert result.previous is None
    names = [r.name for r in result.validation.results]
    assert names == [
        "document-coverage",
        "review-queue",
        "graph-integrity",
        "evidence-alignment",
        "retrieval-visibility",
        "golden-questions",
    ]
    assert result.manifest.documents.keys() == {"MAN-600@2", "MAN-450@1", "MAN-300@1"}
    assert result.manifest.counts == {"instructions": 7, "passages": 22, "held_for_review": 3, "unsupported": 1}


def test_failed_candidate_never_becomes_active(memory_app: App) -> None:
    memory_app.releases.publish(V1)
    bad = memory_app.releases.publish(V2, [StaleTemperatureFault("HO-600", "0.5")])
    assert not bad.activated
    failed = {r.name for r in bad.validation.results if not r.passed}
    assert failed == {"evidence-alignment", "golden-questions"}
    assert _status(memory_app, "R0002") is ReleaseStatus.FAILED
    active = memory_app.registry.active()
    assert active is not None
    assert active.manifest.release_id == "R0001"
    with pytest.raises(ReleaseError, match="only a validated release"):
        memory_app.releases.switch("R0002")


def test_dropped_passages_fail_alignment_and_visibility(memory_app: App) -> None:
    result = memory_app.releases.build_candidate(V1, [DropPassagesFault("MAN-450")])
    failed = {r.name for r in result.validation.results if not r.passed}
    assert {"evidence-alignment", "retrieval-visibility", "golden-questions"} <= failed


def test_candidate_is_invisible_until_switched_then_rollback_restores(memory_app: App) -> None:
    memory_app.releases.publish(V1)
    candidate = memory_app.releases.build_candidate(V2)
    assert candidate.validation.passed
    active = memory_app.registry.active()
    assert active is not None
    assert active.manifest.release_id == "R0001", "a validated candidate does not serve until switched"
    assert memory_app.releases.switch("R0002") == "R0001"
    target, previous = memory_app.releases.rollback()
    assert (target, previous) == ("R0001", "R0002")
    assert _status(memory_app, "R0002") is ReleaseStatus.RETIRED


def test_rollback_without_previous_and_discard_rules(memory_app: App) -> None:
    with pytest.raises(ReleaseError, match="no previous"):
        memory_app.releases.rollback()
    memory_app.releases.publish(V1)
    memory_app.releases.publish(V2)
    with pytest.raises(ReleaseError, match="cannot be discarded"):
        memory_app.releases.discard("R0002")
    memory_app.releases.discard("R0001")
    assert _status(memory_app, "R0001") is ReleaseStatus.DISCARDED
    with pytest.raises(ReleaseError):
        memory_app.releases.rollback()
    with pytest.raises(ReleaseError, match="does not exist"):
        memory_app.releases.switch("R0404")
    with pytest.raises(ReleaseError, match="does not exist"):
        memory_app.releases.discard("R0404")


def test_switch_refuses_a_release_missing_from_a_store(memory_app: App) -> None:
    memory_app.releases.publish(V1)
    memory_app.releases.build_candidate(V2)
    memory_app.resettables[1].reset_all()  # the passage store lost everything
    with pytest.raises(ReleaseError, match="not readable in every store"):
        memory_app.releases.switch("R0002")


def test_parse_fault() -> None:
    assert parse_fault("drop-passages:MAN-450").name == "drop-passages:MAN-450"
    assert parse_fault("stale-temperature:HO-600:0.5").name == "stale-temperature:HO-600:0.5"
    for bad in ("nope", "stale-temperature:HO-600", "stale-temperature:HO-600:x", "drop-passages:"):
        with pytest.raises(ValueError, match=r"unknown fault|could not convert"):
            parse_fault(bad)


def test_rollback_to_a_discarded_release_is_refused_with_a_clear_reason(memory_app: App) -> None:
    memory_app.releases.publish(V1)
    memory_app.releases.publish(V2)
    memory_app.releases.discard("R0001")
    with pytest.raises(ReleaseError, match="was discarded"):
        memory_app.releases.rollback()
    active = memory_app.registry.active()
    assert active is not None
    assert active.manifest.release_id == "R0002"
