"""Behavior every community store must share (in memory and Neo4j). The members must already exist as entities."""

from __future__ import annotations

from dataclasses import replace

from kg_poc.docint.graph.communities.model import Community
from kg_poc.docint.graph.communities.ports import CommunityStore


def check_community_store_contract(store: CommunityStore, members: tuple[str, str, str, str]) -> None:
    store.reset_all()
    store.ensure_schema()
    assert store.load() == []
    first = Community(
        "C001", "Acme / ABC", "3 linked entities.", members[:3], ("A@1", "B@1"), "2026-11-29T10:00:00+00:00"
    )
    second = Community("C002", "Globex", "1 entity.", members[3:], ("G@1",), "2026-11-29T10:00:00+00:00")
    store.replace([first, second])
    assert store.load() == [first, second]
    assert first.size == 3
    # replacing stores exactly these communities and no others, and never duplicates
    changed = replace(first, summary="Changed.")
    store.replace([changed])
    store.replace([changed])
    assert store.load() == [changed]
    store.replace([])
    assert store.load() == []
    store.replace([second])
    store.reset_all()
    assert store.load() == []
