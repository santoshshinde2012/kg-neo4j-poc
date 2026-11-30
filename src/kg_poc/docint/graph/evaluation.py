"""Precision and recall per class against a small set of mentions that a person marked right or wrong.

Run it after every change to the rules, the prompt or the model: a drop in one class shows up here before it shows up
in an answer. The marked set is a sample, not a benchmark; keep it growing with the corpus.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from kg_poc.docint.graph.model import GraphBuild
from kg_poc.docint.graph.resolution.names import clean_name

DEFAULT_FLOOR = 0.9


@dataclass(frozen=True, slots=True)
class GoldItem:
    """One expected entity or relation from the gold file."""

    doc: str
    label: str
    name: str
    right: bool


@dataclass(frozen=True, slots=True)
class ClassScore:
    """Precision and recall for one entity class."""

    label: str
    right_found: int  # marked right and extracted
    wrong_found: int  # marked wrong and extracted
    right_missed: int  # marked right and not extracted

    @property
    def precision(self) -> float:
        """Return the share of found items that are correct."""
        found = self.right_found + self.wrong_found
        return self.right_found / found if found else 1.0

    @property
    def recall(self) -> float:
        """Return the share of expected items that were found."""
        wanted = self.right_found + self.right_missed
        return self.right_found / wanted if wanted else 1.0


@dataclass(frozen=True, slots=True)
class Evaluation:
    """The scores of an extraction run against the gold file."""

    scores: tuple[ClassScore, ...]
    floor: float
    missed: tuple[str, ...]
    wrong: tuple[str, ...]

    @property
    def passed(self) -> bool:
        """Return whether every class meets the floor."""
        return all(s.precision >= self.floor and s.recall >= self.floor for s in self.scores)


def load_gold(path: Path) -> tuple[list[GoldItem], float]:
    """Load the gold items and the pass floor from a file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    items = [GoldItem(i["doc"], i["label"], i["name"], bool(i["right"])) for i in data["items"]]
    return items, float(data.get("floor", DEFAULT_FLOOR))


def evaluate(build: GraphBuild, gold: list[GoldItem], floor: float = DEFAULT_FLOOR) -> Evaluation:
    """Score the build against the gold items."""
    extracted = {(m.doc_id, m.label, clean_name(m.name)) for m in build.mentions}
    tally: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    missed: list[str] = []
    wrong: list[str] = []
    for g in gold:
        found = (g.doc, g.label, clean_name(g.name)) in extracted
        label = f"{g.doc}: {g.label} '{g.name}'"
        if g.right and found:
            tally[g.label][0] += 1
        elif g.right:
            tally[g.label][2] += 1
            missed.append(label)
        elif found:
            tally[g.label][1] += 1
            wrong.append(label)
    scores = tuple(ClassScore(label, *counts) for label, counts in sorted(tally.items()))
    return Evaluation(scores, floor, tuple(missed), tuple(wrong))


def render(result: Evaluation) -> str:
    """Format the evaluation as a text table."""
    lines = [f"{'class':<14} {'precision':>9} {'recall':>7}  (marked sample, floor {result.floor:.2f})"]
    for s in result.scores:
        flag = "" if s.precision >= result.floor and s.recall >= result.floor else "  BELOW FLOOR"
        lines.append(f"{s.label:<14} {s.precision:>9.2f} {s.recall:>7.2f}{flag}")
    lines.extend(f"  missed: {m}" for m in result.missed)
    lines.extend(f"  wrong: {w}" for w in result.wrong)
    lines.append("evaluation: ok" if result.passed else "evaluation: below the floor")
    return "\n".join(lines)
