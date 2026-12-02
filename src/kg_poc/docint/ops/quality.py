"""The four answer-quality measures, computed from a golden run with checks that need no model.

faithfulness: of the claims written, the share the answer checker kept.
judged faithfulness (when the run had a judge): of the claims kept, the share an independent judge finds supported by
the evidence each cites (see ``kg_poc.docint.qa.faithfulness``).
context precision: of the sources cited, the share that belong to the expected documents.
context recall: of the expected documents, the share that were cited.
answer relevance: the share of the question's meaningful words the answer text covers.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kg_poc.docint.qa.evaluation import Result, faithfulness_of
from kg_poc.docint.qa.terms import support, terms


@dataclass(frozen=True, slots=True)
class Quality:
    """Answer quality numbers over a set of results."""

    faithfulness: float
    context_precision: float
    context_recall: float
    answer_relevance: float
    answered: int
    with_expected_doc: int
    judged: float | None = None  # judged faithfulness, when the run had a judge and some answer has claims
    judge: str = ""


def _mean(values: Sequence[float]) -> float:
    """Return the mean of the values, or zero when there are none."""
    return round(sum(values) / len(values), 3) if values else 1.0


def measure(results: Sequence[Result]) -> Quality:
    """Measure answer quality over the results."""
    answered = [r for r in results if r.answer.claims]
    faith = [len(r.answer.claims) / (len(r.answer.claims) + r.answer.unsupported) for r in answered]
    rel = [support(terms(r.answer.question), r.answer.text) for r in answered]
    expecting = [r for r in answered if r.gold.doc]
    precision, recall = [], []
    for r in expecting:
        cited = {i.doc_id for i in r.answer.evidence if i.doc_id}
        hit = r.gold.doc in cited
        precision.append(1.0 if hit and len(cited) == 1 else (1 / len(cited) if hit and cited else 0.0))
        recall.append(1.0 if hit else 0.0)
    judged = faithfulness_of(list(results))
    judge = next((r.faithfulness.judge for r in results if r.faithfulness is not None), "")
    return Quality(
        _mean(faith),
        _mean(precision),
        _mean(recall),
        _mean(rel),
        len(answered),
        len(expecting),
        None if judged is None else round(judged, 3),
        judge,
    )


def render(q: Quality) -> str:
    """Format the quality numbers as text."""
    lines = [
        f"Answer quality over {q.answered} answered golden questions ({q.with_expected_doc} name a document)",
        "",
        f"  faithfulness       {q.faithfulness:.2f}",
        f"  context precision  {q.context_precision:.2f}",
        f"  context recall     {q.context_recall:.2f}",
        f"  answer relevance   {q.answer_relevance:.2f}",
    ]
    if q.judged is not None:
        lines.append(f"  judged faithful    {q.judged:.2f} ({q.judge} judge)")
    return "\n".join(lines)
