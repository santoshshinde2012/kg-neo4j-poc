"""Compare with the last good run.

A change to a prompt, model, chunk size or embedding goes live only when a golden run on the new setup is no worse
than the run that was accepted before.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kg_poc.docint.qa.evaluation import Result
from kg_poc.docint.qa.terms import terms


@dataclass(frozen=True, slots=True)
class Snapshot:
    """The answer to one question, saved to compare against later."""

    question: str
    as_of: str
    passed: bool
    rung: str
    path: str
    sources: tuple[str, ...]
    words: tuple[str, ...]  # the meaningful words of the answer text, so a changed answer is noticed
    asked_by: str = ""  # the person a question is asked as, when the question names one

    @property
    def key(self) -> str:
        """Return the key that identifies the snapshot's question."""
        return f"{self.question}|{self.as_of}|{self.asked_by}"


class LastGoodStore(Protocol):
    """Port for the store that keeps the last good answers."""

    def load(self) -> list[Snapshot] | None:
        """Load the last good snapshots, or None when there are none."""

    def save(self, snapshots: Sequence[Snapshot]) -> None:
        """Save the snapshots."""


class InMemoryLastGood:
    """In-memory last-good answer store, for tests and the offline demo."""

    def __init__(self) -> None:
        """Create the in-memory last good."""
        self._saved: list[Snapshot] | None = None

    def load(self) -> list[Snapshot] | None:
        """Return the last good snapshots, or None when there are none."""
        return None if self._saved is None else list(self._saved)

    def save(self, snapshots: Sequence[Snapshot]) -> None:
        """Save the snapshots."""
        self._saved = list(snapshots)


class JsonLastGood:
    """Last-good answer store kept in a JSON file."""

    def __init__(self, path: Path) -> None:
        """Create the JSON last good."""
        self._path = path

    def load(self) -> list[Snapshot] | None:
        """Load the last good snapshots from the file, or None when there are none."""
        if not self._path.is_file():
            return None
        rows = json.loads(self._path.read_text(encoding="utf-8"))
        return [Snapshot(**{**r, "sources": tuple(r["sources"]), "words": tuple(r["words"])}) for r in rows]

    def save(self, snapshots: Sequence[Snapshot]) -> None:
        """Save the snapshots."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            {
                "question": s.question,
                "as_of": s.as_of,
                "passed": s.passed,
                "rung": s.rung,
                "path": s.path,
                "sources": list(s.sources),
                "words": list(s.words),
                "asked_by": s.asked_by,
            }
            for s in snapshots
        ]
        self._path.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def snapshot(results: Sequence[Result]) -> list[Snapshot]:
    """Reduce the results to a snapshot of each answer."""
    return [
        Snapshot(
            r.gold.question,
            r.gold.as_of or "",
            r.passed,
            r.answer.rung.name,
            r.answer.route.path,
            tuple(sorted({i.doc_id for i in r.answer.evidence if i.doc_id})),
            tuple(sorted(terms(r.answer.text))),
            r.gold.requester.user if r.gold.requester else "",
        )
        for r in results
    ]


@dataclass(frozen=True, slots=True)
class Comparison:
    """What changed between the last good answers and the current ones."""

    regressions: tuple[str, ...]
    changes: tuple[str, ...]  # differences that are not failures, for a person to look at
    fixed: tuple[str, ...]
    baseline: bool  # True when there was no last good run to compare with


def compare(last: Sequence[Snapshot] | None, now: Sequence[Snapshot]) -> Comparison:
    """Compare the current snapshots with the last good ones."""
    failing = tuple(f"fails now: {s.question}" for s in now if not s.passed)
    if last is None:
        return Comparison(failing, (), (), baseline=True)
    before = {s.key: s for s in last}
    regressions = list(failing)
    changes: list[str] = []
    fixed: list[str] = []
    for s in now:
        old = before.get(s.key)
        if old is None:
            changes.append(f"new question: {s.question}")
            continue
        if old.passed and not s.passed:
            continue
        if not old.passed and s.passed:
            fixed.append(s.question)
        if (old.rung, old.path) != (s.rung, s.path):
            changes.append(f"{s.question}: {old.rung}/{old.path} became {s.rung}/{s.path}")
        elif old.sources != s.sources:
            changes.append(f"{s.question}: sources changed from {', '.join(old.sources)} to {', '.join(s.sources)}")
        elif old.words != s.words:
            changes.append(f"{s.question}: the answer text changed")
    regressions += [f"missing now: {q}" for q in before if q not in {s.key for s in now}]
    return Comparison(tuple(regressions), tuple(changes), tuple(fixed), baseline=False)


def render(c: Comparison) -> str:
    """Format the comparison as text."""
    lines = ["Compare with the last good run" + (" (none yet: this run is the baseline)" if c.baseline else ""), ""]
    lines += [f"  REGRESSION  {r}" for r in c.regressions] or ["  no regressions"]
    lines += [f"  changed     {x}" for x in c.changes]
    lines += [f"  fixed       {x}" for x in c.fixed]
    return "\n".join(lines)
