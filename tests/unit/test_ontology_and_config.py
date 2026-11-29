from __future__ import annotations

from pathlib import Path

from kg_poc.config import Settings
from kg_poc.domain.ontology import NODE_LABELS, RELATIONSHIPS, is_permitted


def test_contract_permits_only_declared_relationships() -> None:
    assert is_permitted("FOR_FOOD", "UseInstruction", "Food")
    assert not is_permitted("FOR_FOOD", "Appliance", "Food"), "an appliance is never linked to a food directly"
    assert not is_permitted("IN_MODE", "Mode", "UseInstruction"), "direction is part of the contract"
    assert {r.source for r in RELATIONSHIPS} | {r.target for r in RELATIONSHIPS} <= NODE_LABELS


def test_settings_from_env_defaults_and_overrides() -> None:
    assert Settings.from_env({}).backend == "neo4j"
    assert Settings.from_env({}).passage_store == "neo4j-fulltext"
    mem = Settings.from_env({"KG_BACKEND": "memory"})
    assert (mem.backend, mem.passage_store) == ("memory", "memory-keyword")
    s = Settings.from_env(
        {"NEO4J_URI": "bolt://localhost:1", "KG_PASSAGE_STORE": "file-vector", "KG_STATE_DIR": "state-dir"}
    )
    assert (s.neo4j_uri, s.passage_store, s.state_dir) == ("bolt://localhost:1", "file-vector", Path("state-dir"))
