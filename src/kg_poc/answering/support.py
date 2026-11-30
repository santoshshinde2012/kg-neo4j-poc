"""Assertion-to-passage support check (the hybrid design article).

A citation counts only if it supports this specific claim.
"""

from __future__ import annotations

from kg_poc.domain.answers import SupportResult
from kg_poc.domain.model import Passage, UseInstruction
from kg_poc.ingest.extract.text import normalize


class PassageSupportChecker:
    """Checks that a passage really states the value an instruction claims."""

    def check(self, instruction: UseInstruction, passage: Passage | None) -> SupportResult:
        """Check whether the passage supports the instruction."""
        if passage is None:
            return SupportResult(False, None, ("no passage with the assertion's evidence identity was retrieved",))
        failures: list[str] = []
        a, p = instruction.evidence, passage.evidence
        if (a.doc_version_id, a.sha256, a.page, a.row) != (p.doc_version_id, p.sha256, p.page, p.row):
            failures.append(f"evidence identity differs: assertion {a.short()} vs passage {p.short()}")
        text = normalize(passage.text)
        for manual, value in (
            ("food", instruction.food_mention),
            ("mode", instruction.mode_mention),
            ("accessory", instruction.accessory),
            ("cook time", instruction.cook_time),
        ):
            if normalize(value) not in text:
                failures.append(f"passage does not mention the {manual} '{value}'")
        if f"temperature: {normalize(instruction.temperature_text)};" not in text:
            failures.append(f"passage does not state the temperature '{instruction.temperature_text}'")
        if f"unit: {normalize(instruction.unit)};" not in text:
            failures.append(f"passage does not state the unit '{instruction.unit}'")
        for q in instruction.qualifiers:
            if not q.text:
                failures.append(f"qualifier {q.marker} has no text")
            elif normalize(f"{q.marker}: {q.text}") not in text:
                failures.append(f"qualifier {q.marker} and its text are not in the passage")
        return SupportResult(not failures, passage.passage_id, tuple(failures))
