"""Behavior every release registry must share."""

from __future__ import annotations

from typing import Protocol

import pytest

from kg_poc.domain.release import ReleaseManifest, ReleaseStatus
from kg_poc.ports import ReleaseRegistry, Resettable


class RegistryUnderTest(ReleaseRegistry, Resettable, Protocol):
    pass


def manifest(release_id: str) -> ReleaseManifest:
    return ReleaseManifest(
        release_id,
        "2026-01-01T00:00:00+00:00",
        "manual-slice/1",
        "v1",
        f"g:{release_id}",
        f"p:{release_id}",
        {"MAN-T@1": "a" * 64},
        {"instructions": 1},
    )


def check_registry_contract(registry: RegistryUnderTest) -> None:
    registry.reset_all()
    registry.ensure_schema()
    assert registry.active() is None
    assert registry.previous() is None
    assert registry.next_release_id() == "R0001"

    registry.register(manifest("R0001"))
    assert registry.next_release_id() == "R0002"
    record = registry.get("R0001")
    assert record is not None
    assert record.status is ReleaseStatus.CANDIDATE
    assert record.manifest == manifest("R0001")
    with pytest.raises(Exception, match="R0001"):
        registry.register(manifest("R0001"))

    registry.set_status("R0001", ReleaseStatus.VALIDATED, "ok")
    assert registry.activate("R0001") is None
    active = registry.active()
    assert active is not None
    assert (active.manifest.release_id, active.status) == ("R0001", ReleaseStatus.ACTIVE)

    registry.register(manifest("R0002"))
    registry.set_status("R0002", ReleaseStatus.VALIDATED)
    assert registry.activate("R0002") == "R0001"
    assert registry.previous() == "R0001"
    old = registry.get("R0001")
    assert old is not None
    assert old.status is ReleaseStatus.RETIRED

    # Re-activating the active release changes nothing.
    assert registry.activate("R0002") == "R0002"
    assert registry.previous() == "R0001"

    # Rolling back swaps active and previous.
    assert registry.activate("R0001") == "R0002"
    assert registry.previous() == "R0002"

    with pytest.raises(KeyError):
        registry.activate("R0404")
    with pytest.raises(KeyError):
        registry.set_status("R0404", ReleaseStatus.FAILED)

    assert [r.manifest.release_id for r in registry.list_releases()] == ["R0001", "R0002"]
    actions = [e.action for e in registry.history()]
    assert actions[:3] == ["registered", "status:validated", "activated"]
    assert actions.count("activated") == 4
    registry.reset_all()
    assert registry.list_releases() == []
