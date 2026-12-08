"""Moving a live entity graph from ontology docint/1 to docint/2 without changing an answer.

The change: a site in a region was RELATED_TO {type: 'located_in'}; in docint/2 it is its own LOCATED_IN relation.
The steps are expand (readers accept both shapes), backfill in batches, prove with the golden questions and an
evidence guard, switch the version pointer, and contract (the old shape and the dual read go away).

Until the contract step, rollback is moving the pointer back, because every reader accepts both shapes. After it,
going back is a new forward migration.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Protocol

from kg_poc.docint.graph.memory_store import InMemoryEntityStore
from kg_poc.docint.graph.model import Fact
from kg_poc.docint.graph.ontology import LOCATED_IN, ONTOLOGIES, ONTOLOGY, ONTOLOGY_V2
from kg_poc.docint.ports import DocReader
from kg_poc.docint.qa.evaluation import Result

FROM_VERSION = ONTOLOGY.version
TO_VERSION = ONTOLOGY_V2.version
LEGACY_TYPE = "RELATED_TO"
LEGACY_KIND = "located_in"
NEW_TYPE = LOCATED_IN.name


class MigrationError(Exception):
    """A step was refused; nothing was changed."""


@dataclass(frozen=True, slots=True)
class Pointer:
    """Which ontology version is active, whether readers still accept the old shape, and what cannot come back."""

    version: str = FROM_VERSION
    dual_read: bool = True
    retired: tuple[str, ...] = ()

    def switch_to(self, version: str) -> Pointer:
        """Point at another version. A retired version is refused: going back to it needs a forward migration."""
        if version not in ONTOLOGIES:
            raise MigrationError(f"unknown ontology version '{version}'")
        if version in self.retired:
            raise MigrationError(
                f"{version} was contracted away, so moving the pointer back is no longer a rollback; "
                f"write a forward migration from {self.version} instead"
            )
        return replace(self, version=version)

    def contracted(self) -> Pointer:
        """Stop reading the old shape and retire the old version. Only from the new version."""
        if self.version != TO_VERSION:
            raise MigrationError(f"contract only from {TO_VERSION}; the pointer is at {self.version}")
        return Pointer(TO_VERSION, dual_read=False, retired=tuple(sorted({*self.retired, FROM_VERSION})))


@dataclass(frozen=True, slots=True)
class BackfillReport:
    """What one backfill run did."""

    migrated: int  # old relations replaced by LOCATED_IN in this run
    already: int  # LOCATED_IN relations that were there before this run (a rerun finds them)
    skipped: int  # old relations left alone because their endpoints do not fit LOCATED_IN
    failed: int  # rows whose batch did not commit
    batches: int
    errors: tuple[str, ...] = ()

    def lines(self) -> list[str]:
        """The report as readable lines."""
        out = [
            f"migrated {self.migrated}, already migrated {self.already}, skipped {self.skipped}, "
            f"failed {self.failed} (in {self.batches} batches)"
        ]
        return out + [f"  error: {e}" for e in self.errors]


@dataclass(frozen=True, slots=True)
class Shapes:
    """How many location facts are in each shape."""

    legacy: int  # RELATED_TO {type: 'located_in'}
    new: int  # LOCATED_IN
    other_related: int  # RELATED_TO of every other kind, which the migration never touches


@dataclass(frozen=True, slots=True)
class Guard:
    """The evidence guard: every fact still points at a chunk and a sentence, and location facts keep their chunks."""

    facts: int
    missing_evidence: int
    location_chunks: tuple[str, ...]  # (source > target @ chunk) for every location fact, sorted

    @property
    def ok(self) -> bool:
        """True when no fact lost its evidence."""
        return self.missing_evidence == 0


class MigrationStore(Protocol):
    """Port: the graph operations the migration needs. Neo4j and in-memory implementations share one contract."""

    def pointer(self) -> Pointer:
        """The active pointer (docint/1 with dual read when none was saved)."""
        ...

    def save_pointer(self, pointer: Pointer) -> None:
        """Save the pointer."""
        ...

    def shapes(self) -> Shapes:
        """Count the location facts in each shape."""
        ...

    def backfill(self, batch_size: int) -> BackfillReport:
        """Replace every old-shape location fact with LOCATED_IN, in batches, copying every property."""
        ...

    def guard(self) -> Guard:
        """Run the evidence guard."""
        ...

    def locations(self, dual_read: bool) -> list[tuple[str, str, str]]:
        """(place, region, chunk id) for every location fact; the old shape only while dual read is on."""
        ...


def is_legacy(f: Fact) -> bool:
    """A location fact in the old shape."""
    return f.type == LEGACY_TYPE and f.related_kind == LEGACY_KIND


def fits_new_shape(source_label: str, target_label: str) -> bool:
    """Whether LOCATED_IN may connect the two classes."""
    return ONTOLOGY_V2.allows(NEW_TYPE, source_label, target_label)


class InMemoryMigration:
    """The migration over the in-memory entity store, for tests and runs with no Docker."""

    def __init__(self, store: InMemoryEntityStore, docs: DocReader) -> None:
        """Create the in-memory migration."""
        self._store = store
        self._docs = docs
        self._pointer = Pointer()

    def pointer(self) -> Pointer:
        """The active pointer."""
        return self._pointer

    def save_pointer(self, pointer: Pointer) -> None:
        """Save the pointer."""
        self._pointer = pointer

    def shapes(self) -> Shapes:
        """Count the location facts in each shape."""
        facts = self._store.load().facts
        return Shapes(
            legacy=sum(is_legacy(f) for f in facts),
            new=sum(f.type == NEW_TYPE for f in facts),
            other_related=sum(f.type == LEGACY_TYPE and not is_legacy(f) for f in facts),
        )

    def backfill(self, batch_size: int) -> BackfillReport:
        """Replace the old shape, one batch at a time, keeping every field of each fact."""
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        build = self._store.load()
        labels = {e.id: e.label for e in build.entities}
        already = sum(f.type == NEW_TYPE for f in build.facts)
        todo = [f for f in build.facts if is_legacy(f) and fits_new_shape(labels[f.source_id], labels[f.target_id])]
        skipped = sum(is_legacy(f) for f in build.facts) - len(todo)
        moved = {f.id: replace(f, type=NEW_TYPE, ontology_version=TO_VERSION) for f in todo}
        self._store.write(replace(build, facts=tuple(moved.get(f.id, f) for f in build.facts)))
        batches = -(-len(todo) // batch_size)
        return BackfillReport(len(todo), already, skipped, 0, batches)

    def guard(self) -> Guard:
        """Run the evidence guard."""
        build = self._store.load()
        chunks = {c.id for d in self._docs.documents() for c in self._docs.chunks(d.id)}
        missing = sum(not (f.chunk_id and f.sentence and f.chunk_id in chunks) for f in build.facts)
        return Guard(len(build.facts), missing, location_chunks(self.locations(dual_read=True)))

    def locations(self, dual_read: bool) -> list[tuple[str, str, str]]:
        """(place, region, chunk id) for every location fact."""
        build = self._store.load()
        names = {e.id: e.name for e in build.entities}
        return sorted(
            (names[f.source_id], names[f.target_id], f.chunk_id)
            for f in build.facts
            if f.type == NEW_TYPE or (dual_read and is_legacy(f))
        )


def location_chunks(rows: Iterable[tuple[str, str, str]]) -> tuple[str, ...]:
    """Location facts as sorted readable strings."""
    return tuple(sorted(f"{a} > {b} @ {c}" for a, b, c in rows))


@dataclass(frozen=True, slots=True)
class GoldenRecord:
    """One golden question as answered on one ontology version."""

    key: str
    rung: str
    path: str
    passed: bool
    cited: tuple[str, ...]
    text: str


@dataclass(frozen=True, slots=True)
class Difference:
    """One way a golden answer changed between two versions, and why when the change was expected."""

    key: str
    what: str
    before: str
    after: str
    reason: str = ""

    @property
    def expected(self) -> bool:
        """True when the change has a reason."""
        return bool(self.reason)


def records(results: Sequence[Result]) -> list[GoldenRecord]:
    """Golden results as records that can be saved and compared."""
    out = []
    for r in results:
        who = r.gold.requester.user if r.gold.requester else ""
        key = " | ".join(x for x in (r.gold.question, r.gold.as_of or "", who) if x)
        cited = tuple(sorted({i.chunk_id for i in r.answer.evidence if i.chunk_id}))
        out.append(GoldenRecord(key, r.answer.rung.name, r.answer.route.path, r.passed, cited, r.answer.text))
    return out


def save(path: Path, version: str, rows: Sequence[GoldenRecord]) -> None:
    """Write the golden records of one version as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"ontology_version": version, "questions": [asdict(r) for r in rows]}
    path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load(path: Path) -> list[GoldenRecord]:
    """Read golden records written by ``save``."""
    rows = json.loads(path.read_text(encoding="utf-8"))["questions"]
    return [GoldenRecord(**{**r, "cited": tuple(r["cited"])}) for r in rows]


@dataclass(frozen=True, slots=True)
class Expected:
    """A difference the change is allowed to make: which question and field, and why."""

    key: str
    what: str
    reason: str


# The location change keeps every answer the same (the dual read gives both shapes one wording), so nothing is
# expected to differ. A change that rewords answers lists each difference here with its reason.
EXPECTED: tuple[Expected, ...] = ()


def compare(
    before: Sequence[GoldenRecord], after: Sequence[GoldenRecord], expected: Sequence[Expected] = EXPECTED
) -> list[Difference]:
    """Every difference between two golden runs, with the reason when it is on the expected list."""
    reasons = {(e.key, e.what): e.reason for e in expected}
    old = {r.key: r for r in before}
    new = {r.key: r for r in after}
    out: list[Difference] = []
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if a is None or b is None:
            out.append(Difference(key, "question", _presence(a), _presence(b)))
            continue
        for what in ("rung", "path", "passed", "cited", "text"):
            x, y = getattr(a, what), getattr(b, what)
            if x != y:
                out.append(Difference(key, what, _show(x), _show(y), reasons.get((key, what), "")))
    return out


def _presence(record: GoldenRecord | None) -> str:
    """Whether a question was in a run."""
    return "absent" if record is None else "present"


def _show(value: object) -> str:
    """A field value as short text."""
    if isinstance(value, tuple):
        return ", ".join(value) or "(none)"
    return str(value)
