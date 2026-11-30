"""The answer screen as text: what kind of answer first, then the answer, then where it came from."""

from __future__ import annotations

import json
from dataclasses import asdict

from kg_poc.docint.qa.model import DocAnswer, EvidenceItem


def _source(item: EvidenceItem) -> str:
    """Format an evidence item's source."""
    if not item.doc_id:
        return item.text
    where = f"{item.doc_title} {item.version}, page {item.page}"
    if item.section:
        where += f", {item.section}"
    dates = f"valid from {item.valid_from or '?'}" + (f" to {item.valid_to}" if item.valid_to else "")
    box = f", box {tuple(round(v, 1) for v in item.box)}" if item.box else ""
    return f"{where} ({dates}{box})"


def render(answer: DocAnswer) -> str:
    """Format the answer as text."""
    lines = [f"[{answer.rung.value.upper()}]  route: {answer.route.path} ({answer.route.reason})", "", answer.text]
    for warning in answer.warnings:
        lines.append(f"  ! {warning}")
    if answer.choices:
        lines += ["", *(f"  {n}. {c}" for n, c in enumerate(answer.choices, start=1))]
    if answer.cause is not None and not answer.choices:
        lines.append(f"  Why: {answer.cause.value}")
    if answer.evidence:
        lines += ["", "Sources:"]
        lines += [f"  [{i.id}] {_source(i) if i.doc_id else 'query result'}" for i in answer.evidence]
    if answer.related:
        lines += ["", "Related, not an answer:"]
        lines += [f"  [{i.id}] {_source(i)}: {i.text[:100]}" for i in answer.related]
    if answer.next_step:
        lines += ["", answer.next_step]
    for note in answer.notes:
        lines.append(f"  note: {note}")
    return "\n".join(lines)


def to_json(answer: DocAnswer) -> str:
    """Serialize the answer as JSON."""
    return json.dumps(asdict(answer), indent=2, default=str)
