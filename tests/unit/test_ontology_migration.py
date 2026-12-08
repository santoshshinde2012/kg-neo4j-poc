"""The ontology migration from docint/1 to docint/2 (LOCATED_IN), in memory: rules, reports and the whole demo."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from kg_poc.adapters.docint.ollama_extractor import OllamaExtractor
from kg_poc.composition import build_app
from kg_poc.config import Settings
from kg_poc.docint.graph.memory_store import InMemoryEntityStore
from kg_poc.docint.graph.migration import (
    FROM_VERSION,
    TO_VERSION,
    BackfillReport,
    Expected,
    GoldenRecord,
    InMemoryMigration,
    MigrationError,
    Pointer,
    compare,
    load,
    save,
)
from kg_poc.docint.graph.model import Fact
from kg_poc.docint.graph.ontology import ONTOLOGIES, ONTOLOGY, ONTOLOGY_V2
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.qa.handlers import fact_verb
from kg_poc.docint.qa.router import RuleRouter
from kg_poc.migrate_demo import Demo, main
from tests.contracts.ontology_migration_contract import check_migration_contract

SITE = "The Supplier provides installation support at the Orion site in the EU region."


def _fact(type_: str, kind: str = "") -> Fact:
    return Fact("f", "location:a", "location:b", type_, kind, 0.7, "s", "C:c001", "C@1", "run")


def test_version_2_adds_located_in_and_drops_the_old_kind() -> None:
    assert (ONTOLOGY.version, ONTOLOGY_V2.version) == ("docint/1", "docint/2")
    assert set(ONTOLOGIES) == {"docint/1", "docint/2"}
    assert ONTOLOGY_V2.allows("LOCATED_IN", "Location", "Location")
    assert not ONTOLOGY_V2.allows("LOCATED_IN", "Organization", "Location")
    assert not ONTOLOGY.allows("LOCATED_IN", "Location", "Location")
    assert "located_in" in ONTOLOGY.related_kinds
    assert "located_in" not in ONTOLOGY_V2.related_kinds
    assert "LOCATED_IN (Location -> Location)" in ONTOLOGY_V2.prompt()
    assert "LOCATED_IN" not in ONTOLOGY.prompt()


def test_the_extractors_follow_the_ontology_and_say_which_one_in_their_version() -> None:
    from kg_poc.docint.graph.extractors.rules import RuleExtractor

    old = RuleExtractor()
    new = RuleExtractor(ontology=ONTOLOGY_V2)
    assert old.prompt_version == "rules-4"
    assert new.prompt_version == "rules-4+docint/2"
    assert [(r.type, r.related_kind) for r in old.extract(SITE, "Notes").relations] == [("RELATED_TO", "located_in")]
    assert [(r.type, r.related_kind) for r in new.extract(SITE, "Notes").relations] == [("LOCATED_IN", "")]
    prompts: list[str] = []

    def post(url: str, body: dict[str, object]) -> dict[str, object]:
        del url
        prompts.append(str(body["prompt"]))
        return {"response": "{}"}

    model = OllamaExtractor("http://ollama", "m1", ontology=ONTOLOGY_V2, post=post)
    model.extract("text", "context")
    assert model.prompt_version == "llm-1+docint/2"
    assert "Ontology version: docint/2" in prompts[0]


def test_both_shapes_read_the_same_in_an_answer() -> None:
    assert fact_verb(_fact("RELATED_TO", "located_in")) == "is located in"
    assert fact_verb(_fact("LOCATED_IN")) == "is located in"
    assert fact_verb(_fact("RELATED_TO", "costs")) == "is related to"
    assert fact_verb(_fact("SOMETHING_NEW")) == "SOMETHING_NEW"
    assert RuleRouter().route("What is the Orion site located in?").path == "linked"


def test_the_pointer_moves_freely_until_the_contract() -> None:
    p = Pointer()
    assert (p.version, p.dual_read, p.retired) == (FROM_VERSION, True, ())
    assert p.switch_to(TO_VERSION).switch_to(FROM_VERSION) == p
    with pytest.raises(MigrationError, match="unknown"):
        p.switch_to("docint/9")
    with pytest.raises(MigrationError, match="contract only from"):
        p.contracted()
    done = p.switch_to(TO_VERSION).contracted()
    assert (done.version, done.dual_read, done.retired) == (TO_VERSION, False, (FROM_VERSION,))
    with pytest.raises(MigrationError, match="forward migration"):
        done.switch_to(FROM_VERSION)


def test_golden_runs_compare_field_by_field_and_round_trip(tmp_path: Path) -> None:
    a = GoldenRecord("q1", "ANSWER", "linked", True, ("C:c001",), "x is located in y")
    b = GoldenRecord("q2", "DECLINE", "simple_fact", True, (), "no")
    assert compare([a, b], [a, b]) == []
    reworded = GoldenRecord("q1", "ANSWER", "linked", True, ("C:c001",), "x is in y")
    diffs = compare([a, b], [reworded])
    assert [(d.key, d.what, d.expected) for d in diffs] == [("q1", "text", False), ("q2", "question", False)]
    assert (diffs[1].before, diffs[1].after) == ("present", "absent")
    explained = compare([a], [reworded], [Expected("q1", "text", "the new verb")])
    assert explained[0].expected
    assert explained[0].reason == "the new verb"
    assert compare([b], [GoldenRecord("q2", "DECLINE", "simple_fact", True, ("C:c9",), "no")])[0].before == "(none)"
    save(tmp_path / "g.json", FROM_VERSION, [a, b])
    assert load(tmp_path / "g.json") == [a, b]


def test_the_backfill_report_reads_as_lines() -> None:
    report = BackfillReport(2, 0, 1, 1, 3, ("boom",))
    assert report.lines() == [
        "migrated 2, already migrated 0, skipped 1, failed 1 (in 3 batches)",
        "  error: boom",
    ]


def test_the_in_memory_migration_meets_the_migration_contract() -> None:
    store, docs = InMemoryEntityStore(), InMemoryDocStore()
    check_migration_contract(InMemoryMigration(store, docs), store, docs)


def test_the_whole_demo_passes_in_memory(tmp_path: Path) -> None:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    store = cast("InMemoryEntityStore", app.docint.graph.writer)
    lines: list[str] = []
    demo = Demo(app, InMemoryMigration(store, app.docint.store), tmp_path, say=lines.append)
    assert demo.run() == 0, "\n".join(lines)
    text = "\n".join(lines)
    assert "run 1: migrated 2, already migrated 0, skipped 0, failed 0 (in 2 batches)" in text
    assert "run 2: migrated 0, already migrated 2" in text
    assert "expected differences: none" in text
    assert "evidence guard before: 43 facts, 0 missing" in text
    assert "evidence guard after: 43 facts, 0 missing" in text
    assert "rollback now: refused" in text
    assert "FAIL" not in text
    assert load(tmp_path / "golden-v1.json") == load(tmp_path / "golden-v2.json")


def test_the_command_runs_on_the_memory_backend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in {
        "KG_BACKEND": "memory",
        "KG_PASSAGE_STORE": "memory-keyword",
        "KG_READ_GUARD": "direct",
        "KG_STATE_DIR": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)
    assert main() == 0
    assert (tmp_path / "migration" / "golden-v2.json").exists()


def test_a_difference_is_asked_once_more_before_it_counts(tmp_path: Path) -> None:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    base = GoldenRecord("q", "ANSWER", "linked", True, ("C:c001",), "x")
    odd = GoldenRecord("q", "ANSWER", "linked", True, ("C:c002",), "x")
    answers = [[odd], [base], [odd], [odd]]

    class Flaky(Demo):
        def _golden(self, version: str) -> list[GoldenRecord]:
            del version
            return answers.pop(0)

    lines: list[str] = []
    demo = Flaky(app, InMemoryMigration(InMemoryEntityStore(), app.docint.store), tmp_path, say=lines.append)
    assert demo._against([base], TO_VERSION) == ([base], [])
    after, diffs = demo._against([base], TO_VERSION)
    assert after == [odd]
    assert [(d.what, d.before, d.after, d.expected) for d in diffs] == [("cited", "C:c001", "C:c002", False)]
    assert lines.count("  1 differences on the first try; asking once more") == 2
    assert "    q: cited 'C:c001' -> 'C:c002' (NOT EXPECTED)" in lines


def test_the_demo_fails_when_a_check_fails(tmp_path: Path) -> None:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    lines: list[str] = []
    demo = Demo(app, InMemoryMigration(InMemoryEntityStore(), app.docint.store), tmp_path, say=lines.append)
    demo._check(False, "a check that fails")
    assert lines == ["  FAIL  a check that fails"]
    assert demo.failures == 1
