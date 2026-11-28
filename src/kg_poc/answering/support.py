"""Assertion-to-passage support check (article 052): a citation counts only if it supports this specific claim."""

from __future__ import annotations

from kg_poc.domain.answers import SupportResult
from kg_poc.domain.model import Passage, UseInstruction
from kg_poc.ingest.extract.text import normalize


class PassageSupportChecker:
    def check(self, instruction: UseInstruction, passage: Passage | None) -> SupportResult:
        if passage is None:
            return SupportResult(False, None, ("no passage with the assertion's evidence identity was retrieved",))
        failures: list[str] = []
        a, p = instruction.evidence, passage.evidence
        if (a.doc_version_id, a.sha256, a.page, a.row) != (p.doc_version_id, p.sha256, p.page, p.row):
            failures.append(f"evidence identity differs: assertion {a.short()} vs passage {p.short()}")
        text = normalize(passage.text)
        for label, value in (
            ("crop", instruction.crop_mention),
            ("pest", instruction.pest_mention),
            ("method", instruction.method),
            ("timing", instruction.timing),
        ):
            if normalize(value) not in text:
                failures.append(f"passage does not mention the {label} '{value}'")
        if f"rate: {normalize(instruction.rate_text)};" not in text:
            failures.append(f"passage does not state the rate '{instruction.rate_text}'")
        if f"unit: {normalize(instruction.unit)};" not in text:
            failures.append(f"passage does not state the unit '{instruction.unit}'")
        for q in instruction.qualifiers:
            if not q.text:
                failures.append(f"qualifier {q.marker} has no text")
            elif normalize(f"{q.marker}: {q.text}") not in text:
                failures.append(f"qualifier {q.marker} and its text are not in the passage")
        return SupportResult(not failures, passage.passage_id, tuple(failures))
