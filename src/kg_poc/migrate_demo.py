"""``./run.sh migrate-demo``: promote RELATED_TO {type: 'located_in'} to LOCATED_IN on a live graph, step by step.

Baseline, expand, backfill in batches, dual read, prove with the golden questions and the evidence guard, switch and
roll back with the pointer, contract. Every step prints what it did; the exit code is 0 only when nothing changed
that should not have. The data is the made-up sample corpus in data/docint/corpus.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.access import Requester
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.graph.checker import OntologyChecker
from kg_poc.docint.graph.extractors.rules import RuleExtractor
from kg_poc.docint.graph.harvest import ChunkHarvester
from kg_poc.docint.graph.migration import (
    FROM_VERSION,
    TO_VERSION,
    Difference,
    GoldenRecord,
    Guard,
    MigrationError,
    MigrationStore,
    Pointer,
    compare,
    records,
    save,
)
from kg_poc.docint.graph.ontology import ONTOLOGIES
from kg_poc.docint.qa import evaluation as qa_eval
from kg_poc.wiring.migration import open_migration

ASKER = Requester.of("analyst", ("procurement", "legal", "risk", "finance"))
LOCATION_QUESTION = "What is the Orion site located in?"
BATCH_SIZE = 1  # the sample has two location facts, so a batch of one shows two separate transactions
Say = Callable[[str], None]


@dataclass(slots=True)
class Demo:
    """One run of the migration demo over an app and a migration store."""

    app: App
    migration: MigrationStore
    out_dir: Path
    say: Say = print
    failures: int = 0

    def _step(self, title: str) -> None:
        self.say(f"\n==> {title}")

    def _check(self, ok: bool, line: str) -> None:
        """Print a line with PASS or FAIL in front, and count the failures."""
        self.failures += not ok
        self.say(f"  {'PASS' if ok else 'FAIL'}  {line}")

    def _golden(self, version: str) -> list[GoldenRecord]:
        """Ask every golden question and print how many came out as expected."""
        gold = qa_eval.load(self.app.settings.data_dir / "docint" / "gold" / "answers.json")
        rows = records(qa_eval.run(self.app.docint.ops.evaluator, gold, ASKER))
        passed = sum(r.passed for r in rows)
        self.say(f"  golden questions on {version}: {passed} of {len(rows)} as expected")
        return rows

    def _guard(self, label: str) -> Guard:
        guard = self.migration.guard()
        self.say(
            f"  evidence guard {label}: {guard.facts} facts, {guard.missing_evidence} missing a chunk or a sentence"
        )
        return guard

    def _shapes(self) -> None:
        s = self.migration.shapes()
        self.say(
            f"  shapes: RELATED_TO {{type: 'located_in'}} {s.legacy}, LOCATED_IN {s.new}, "
            f"other RELATED_TO {s.other_related} (never touched)"
        )

    def _location(self, rows: list[GoldenRecord]) -> None:
        row = next((r for r in rows if r.key == LOCATION_QUESTION), None)
        if row is None:
            self._check(False, f"the location question '{LOCATION_QUESTION}' is missing from the golden set")
            return
        self._check(row.passed, f"{LOCATION_QUESTION} -> {row.text.split(' (')[0]} (cites {', '.join(row.cited)})")

    def _against(self, before: list[GoldenRecord], version: str) -> tuple[list[GoldenRecord], list[Difference]]:
        """Ask the golden questions on a version and compare them with an earlier run, printing every difference.

        A difference is asked once more before it counts, so a slow query on a busy machine is not taken for a change
        the migration made; a real change shows up both times.
        """
        after = self._golden(version)
        first = compare(before, after)
        if first:
            self.say(f"  {len(first)} differences on the first try; asking once more")
            after = self._golden(version)
        return after, self._differences(before, after)

    def _differences(self, before: list[GoldenRecord], after: list[GoldenRecord]) -> list[Difference]:
        """Compare two golden runs and print the expected-differences list."""
        diffs = compare(before, after)
        self.say(f"  expected differences: {'none' if not diffs else ''}")
        for d in diffs:
            self.say(f"    {d.key}: {d.what} {d.before!r} -> {d.after!r} ({d.reason or 'NOT EXPECTED'})")
        return diffs

    def baseline(self) -> tuple[list[GoldenRecord], Guard]:
        """Step 1: build everything from the sample corpus under docint/1 and save the golden answers."""
        self._step(f"1/7 baseline: build the graph from the sample documents under {FROM_VERSION}")
        d = self.app.docint
        d.store.ensure_schema()
        d.store.write(d.pipeline.build(entries_from_folder(self.app.settings.data_dir / "docint" / "corpus")))
        d.search.indexer.index_all()
        d.graph.writer.ensure_schema()
        build = d.graph.service.build()
        d.graph.communities.refresh()
        self.migration.save_pointer(Pointer())
        self.say(f"  {len(build.entities)} entities, {len(build.facts)} facts; pointer at {FROM_VERSION}, dual read on")
        self._shapes()
        rows = self._golden(FROM_VERSION)
        save(self.out_dir / "golden-v1.json", FROM_VERSION, rows)
        self.say(f"  saved the answers and cited chunk ids to {self.out_dir / 'golden-v1.json'}")
        self._location(rows)
        return rows, self._guard("before")

    def expand(self) -> None:
        """Step 2: add LOCATED_IN as docint/2 beside the old shape; new facts carry their ontology version."""
        self._step(f"2/7 expand: add LOCATED_IN in {TO_VERSION}, keep the old shape readable")
        old, new = ONTOLOGIES[FROM_VERSION], ONTOLOGIES[TO_VERSION]
        added = [line for line in new.prompt().splitlines() if line not in old.prompt().splitlines()]
        self.say(f"  extraction prompt of {TO_VERSION} (generated from the ontology), lines that changed:")
        self.say("\n".join(f"    + {line}" for line in added))
        before, after = RuleExtractor(ontology=old), RuleExtractor(ontology=new)
        self.say(f"  extractor prompt version: {before.prompt_version} -> {after.prompt_version}")
        chunk = next(c for c in self.app.docint.store.chunks("ORION-SUPPLIER@1") if "region" in c.text)
        harvest = ChunkHarvester(after, OntologyChecker(new)).harvest([chunk], "expand-preview")
        fact = next(f for f in harvest.facts if f.type == "LOCATED_IN")
        self.say(
            f"  a new fact read under {TO_VERSION} (preview, not written): {fact.source_id} -[{fact.type}]-> "
            f"{fact.target_id}, ontology_version {fact.ontology_version}, chunk {fact.chunk_id}"
        )
        self.say("  readers: questions and the Cypher guard accept RELATED_TO {type: 'located_in'} and LOCATED_IN")

    def backfill(self) -> None:
        """Step 3: the batched, idempotent backfill, run twice to show the rerun changes nothing."""
        self._step(f"3/7 backfill in batches of {BATCH_SIZE} (CALL ... IN TRANSACTIONS, ON ERROR CONTINUE)")
        first = self.migration.backfill(BATCH_SIZE)
        self.say("\n".join(f"  run 1: {line}" for line in first.lines()))
        again = self.migration.backfill(BATCH_SIZE)
        self.say("\n".join(f"  run 2: {line}" for line in again.lines()))
        self._check(first.failed == 0 and again.migrated == 0, "safe to rerun: the second run migrated nothing")
        self._check(self.migration.shapes().legacy == 0, "no old-shape location fact is left")
        self._shapes()

    def dual_read(self) -> None:
        """Step 4: the readers see the same places whichever shape a fact is in."""
        self._step("4/7 dual read: the location facts as the readers see them")
        for place, region, chunk in self.migration.locations(dual_read=True):
            self.say(f"  {place} is located in {region} @ {chunk}")

    def prove(self, v1: list[GoldenRecord], before: Guard) -> list[GoldenRecord]:
        """Step 5: the golden questions on docint/2 against the saved docint/1 answers, and the evidence guard."""
        self._step(f"5/7 prove: the golden questions on {TO_VERSION} against the saved {FROM_VERSION} answers")
        self.migration.save_pointer(self.migration.pointer().switch_to(TO_VERSION))
        v2, diffs = self._against(v1, TO_VERSION)
        save(self.out_dir / "golden-v2.json", TO_VERSION, v2)
        self._location(v2)
        self._check(
            sum(r.passed for r in v2) == sum(r.passed for r in v1), "as many golden questions pass as on the baseline"
        )
        self._check(all(d.expected for d in diffs), "every difference between the two runs is expected")
        same_cited = all(a.cited == b.cited for a, b in zip(v1, v2, strict=True))
        self._check(same_cited, f"cited chunk ids are identical for all {len(v2)} questions")
        after = self._guard("after")
        self._check(before.ok and after.ok, "no fact is missing its chunk or sentence, before or after")
        self._check(before.facts == after.facts, f"fact count unchanged ({before.facts} -> {after.facts})")
        self._check(
            before.location_chunks == after.location_chunks,
            "location facts cite the same chunks: " + "; ".join(after.location_chunks),
        )
        return v2

    def switch_and_rollback(self, v2: list[GoldenRecord]) -> None:
        """Step 6: rollback before the contract is only moving the pointer back."""
        self._step("6/7 switch and roll back with the pointer")
        self.say(f"  pointer: {self.migration.pointer().version} (switched in step 5)")
        self.migration.save_pointer(self.migration.pointer().switch_to(FROM_VERSION))
        self.say(f"  rollback: pointer moved back to {self.migration.pointer().version}; no data was touched")
        _, diffs = self._against(v2, FROM_VERSION)
        self._check(not diffs, "the answers are the same after the rollback")
        self.migration.save_pointer(self.migration.pointer().switch_to(TO_VERSION))
        self.say(f"  pointer forward again: {self.migration.pointer().version}")

    def contract(self, v2: list[GoldenRecord]) -> None:
        """Step 7: the old shape and the dual read go away; going back is now a forward migration."""
        self._step("7/7 contract: remove the old shape and the dual read")
        left = self.migration.shapes().legacy
        self._check(left == 0, f"old-shape facts left before the contract: {left}")
        self.migration.save_pointer(self.migration.pointer().contracted())
        p = self.migration.pointer()
        self.say(f"  pointer: {p.version}, dual read {'on' if p.dual_read else 'off'}, retired {', '.join(p.retired)}")
        found = self.migration.locations(dual_read=p.dual_read)
        self._check(len(found) == self.migration.shapes().new, f"LOCATED_IN alone finds all {len(found)} places")
        _, diffs = self._against(v2, TO_VERSION)
        self._check(not diffs, "the answers are the same after the contract")
        try:
            self.migration.pointer().switch_to(FROM_VERSION)
            self._check(False, f"switching back to {FROM_VERSION} was allowed after the contract")
        except MigrationError as exc:
            self.say(f"  rollback now: refused ({exc})")

    def run(self) -> int:
        """Run every step and return the exit code."""
        self.say("Ontology migration: RELATED_TO {type: 'located_in'} becomes LOCATED_IN (made-up sample data)")
        v1, before = self.baseline()
        self.expand()
        self.backfill()
        self.dual_read()
        v2 = self.prove(v1, before)
        self.switch_and_rollback(v2)
        self.contract(v2)
        self.say(f"\nmigrate-demo: {'PASS' if self.failures == 0 else f'FAIL ({self.failures} checks failed)'}")
        return 0 if self.failures == 0 else 1


def main() -> int:
    """Run the demo on the configured backend: the Neo4j that ./run.sh up started, or memory (KG_BACKEND=memory)."""
    settings = Settings.from_env()
    with build_app(settings) as app:
        migration, close = open_migration(settings, app)
        try:
            return Demo(app, migration, settings.state_dir / "migration").run()
        finally:
            close()


if __name__ == "__main__":
    sys.exit(main())
