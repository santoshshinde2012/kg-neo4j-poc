"""Behavior every graph adapter must share. Run against InMemoryGraphStore (unit) and Neo4jGraphStore (integration).

These checks are the Liskov guarantee: the answerer and the release gate can use any implementation that passes.
"""

from __future__ import annotations

from typing import Protocol

from kg_poc.domain.model import EntityKind
from kg_poc.ports import EntityLookup, GraphInspector, GraphWriter, GuidanceQuery, Resettable
from tests.helpers import instruction, small_batch


class GraphUnderTest(GraphWriter, EntityLookup, GuidanceQuery, GraphInspector, Resettable, Protocol):
    pass


def check_graph_contract(store: GraphUnderTest) -> None:
    store.reset_all()
    store.ensure_schema()
    assert not store.has_release("R9001")
    store.write("R9001", small_batch())
    assert store.has_release("R9001")

    # Name resolution keeps ambiguity visible and is case and space insensitive.
    assert [e.id for e in store.find_entities("R9001", EntityKind.CROP, "  crop   b ")] == ["CROP-B"]
    assert [e.id for e in store.find_entities("R9001", EntityKind.CROP, "Group BE crop")] == ["CROP-B", "CROP-E"]
    assert store.find_entities("R9001", EntityKind.PEST, "Crop B") == []
    assert store.find_entities("R9002", EntityKind.CROP, "Crop B") == []
    assert store.product_name("R9001", "P-1") == "Product One"
    assert store.product_name("R9001", "P-404") is None

    # The guidance query returns the whole assertion, scoped by release and optionally by market.
    found = store.find_guidance("R9001", "CROP-B", "PEST-C", None)
    assert found == [instruction()]
    assert store.find_guidance("R9001", "CROP-B", "PEST-C", "M1") == [instruction()]
    assert store.find_guidance("R9001", "CROP-B", "PEST-C", "M2") == []
    assert store.find_guidance("R9001", "CROP-E", "PEST-C", None) == []
    assert store.find_guidance("R9002", "CROP-B", "PEST-C", None) == []
    assert [d.version_id for d in store.labels_for_product("R9001", "P-1")] == ["LBL-T@1"]

    stats = store.integrity("R9001")
    assert (stats.instructions, stats.incomplete_instructions, stats.documents) == (1, 0, 1)
    assert stats.entities == 5
    assert set(stats.relationship_types) == {
        "CONTAINS",
        "HAS_LABEL",
        "FOR_PRODUCT",
        "ON_CROP",
        "TARGETS",
        "STATED_IN",
        "NAMES",
    }
    assert store.instructions("R9001") == [instruction()]

    # Releases are isolated: a second release does not change the first; deleting one leaves the other.
    store.write("R9002", small_batch())
    store.delete_release("R9002")
    assert not store.has_release("R9002")
    assert store.find_guidance("R9001", "CROP-B", "PEST-C", None) == [instruction()]

    # Writing the same release twice is idempotent (stable assertion ids).
    store.write("R9001", small_batch())
    assert store.integrity("R9001").instructions == 1
    store.reset_all()
    assert not store.has_release("R9001")
