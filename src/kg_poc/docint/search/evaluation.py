"""Does the where-am-I line help?

The same questions are asked with and without it, in every search mode, and the share of questions whose right chunk
is in the top results is compared.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from kg_poc.docint.ports import DocReader
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.ports import Retriever

DEFAULT_K = 3


@dataclass(frozen=True, slots=True)
class Question:
    """A search question with the chunk that should be found."""

    text: str
    expect: tuple[tuple[str, str], ...]  # (document id, a piece of the section title in the where-am-I line)
    as_of: str | None = None


@dataclass(frozen=True, slots=True)
class Row:
    """The score of one search strategy."""

    strategy: str
    recall: float  # share of questions with a right chunk in the top k
    mrr: float  # mean reciprocal rank of the first right chunk
    missed: tuple[str, ...]


def load_questions(path: Path) -> tuple[list[Question], int]:
    """Load the evaluation questions from a file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    questions = [
        Question(q["q"], tuple((e.split("|", 1)[0], e.split("|", 1)[1]) for e in q["expect"]), q.get("as_of"))
        for q in data["questions"]
    ]
    return questions, int(data.get("k", DEFAULT_K))


def _right(hit: Hit, question: Question) -> bool:
    """Return whether the hit answers the question."""
    return any(hit.chunk.doc_id == doc and piece in hit.chunk.context_line for doc, piece in question.expect)


def measure(
    strategies: Mapping[str, Retriever],
    docs: DocReader,
    questions: list[Question],
    k: int = DEFAULT_K,
    allowed: frozenset[str] | None = None,
) -> list[Row]:
    """Measure each search strategy over the questions, within the documents a requester may read when given."""
    rows = []
    for name, retriever in strategies.items():
        found = 0
        reciprocal = 0.0
        missed: list[str] = []
        for q in questions:
            dated = frozenset(d.id for d in docs.documents(q.as_of)) if q.as_of else None
            flt = SearchFilter(allowed if dated is None else dated if allowed is None else dated & allowed)
            hits = retriever.search(q.text, k, flt)
            rank = next((i for i, h in enumerate(hits, start=1) if _right(h, q)), 0)
            if rank:
                found += 1
                reciprocal += 1.0 / rank
            else:
                missed.append(q.text)
        rows.append(Row(name, found / len(questions), reciprocal / len(questions), tuple(missed)))
    return rows


Variants = Callable[[bool], Mapping[str, Retriever]]


def compare_context(
    variants: Variants,
    docs: DocReader,
    questions: list[Question],
    k: int = DEFAULT_K,
    allowed: frozenset[str] | None = None,
) -> list[Row]:
    """Every strategy without the where-am-I line, then every strategy with it."""
    rows: list[Row] = []
    for with_context in (False, True):
        label = "with context" if with_context else "no context"
        rows += [
            Row(f"{r.strategy} ({label})", r.recall, r.mrr, r.missed)
            for r in measure(variants(with_context), docs, questions, k, allowed)
        ]
    return rows


def render(rows: list[Row], total: int, k: int) -> str:
    """Format the measurements as a table."""
    lines = [f"{total} questions, right chunk in the top {k}", f"{'strategy':<28} {'recall':>7} {'mrr':>6}"]
    lines += [f"{r.strategy:<28} {r.recall:>7.2f} {r.mrr:>6.2f}" for r in rows]
    return "\n".join(lines)
