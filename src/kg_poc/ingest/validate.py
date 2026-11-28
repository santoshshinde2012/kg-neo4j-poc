"""Contract validation: a draft becomes a published assertion only if every rule passes; otherwise it is held."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from kg_poc.domain.extraction import InstructionDraft
from kg_poc.domain.model import EvidenceRef, HeldInstruction, Qualifier, UseInstruction
from kg_poc.domain.ontology import ALLOWED_UNITS, RATE_BOUNDS, REQUIRED_INSTRUCTION_FIELDS

Rule = Callable[[InstructionDraft], list[str]]


def required_fields(d: InstructionDraft) -> list[str]:
    values = {
        "product_id": d.product_id,
        "crop_id": d.crop_mention,
        "pest_id": d.pest_mention,
        "market": d.market,
        "rate_text": d.rate_text,
        "unit": d.unit,
        "method": d.method,
        "timing": d.timing,
        "passage_id": d.passage_id,
    }
    return [f"missing required field '{f}'" for f in REQUIRED_INSTRUCTION_FIELDS if not values[f]]


def unique_entities(d: InstructionDraft) -> list[str]:
    out: list[str] = []
    for label, mention, found in (
        ("crop", d.crop_mention, d.crop_candidates),
        ("pest", d.pest_mention, d.pest_candidates),
    ):
        if mention and not found:
            out.append(f"{label} '{mention}' is not in the governed vocabulary")
        elif len(found) > 1:
            out.append(f"{label} '{mention}' matches several entities {list(found)}")
    return out


def unit_and_range(d: InstructionDraft) -> list[str]:
    if d.unit and d.unit not in ALLOWED_UNITS:
        return [f"unit '{d.unit}' is not in the contract {sorted(ALLOWED_UNITS)}"]
    if d.rate_text and d.rate_value is None:
        return [f"rate '{d.rate_text}' is not a single number"]
    if d.rate_value is not None and d.unit in RATE_BOUNDS:
        low, high = RATE_BOUNDS[d.unit]
        if not low <= d.rate_value <= high:
            return [f"rate {d.rate_value} {d.unit} is outside the plausible range {low}-{high}"]
    return []


def qualifiers_resolved(d: InstructionDraft) -> list[str]:
    return [
        f"footnote {m} is cited but its text was not found in the table's pages"
        for m in d.markers
        if not d.footnotes.get(m)
    ]


DEFAULT_RULES: tuple[Rule, ...] = (required_fields, unique_entities, unit_and_range, qualifiers_resolved)


class ContractValidator:
    """Open for extension: pass extra rules; the validator itself does not change."""

    def __init__(self, rules: Sequence[Rule] = DEFAULT_RULES, run_id: str = "rules-v1") -> None:
        self._rules = tuple(rules)
        self._run_id = run_id

    def validate(self, drafts: Sequence[InstructionDraft]) -> tuple[list[UseInstruction], list[HeldInstruction]]:
        accepted: list[UseInstruction] = []
        held: list[HeldInstruction] = []
        for d in drafts:
            evidence = EvidenceRef(d.doc_version_id, d.sha256, d.page, d.section, d.row)
            reasons = [r for rule in self._rules for r in rule(d)]
            if reasons:
                summary = f"{d.crop_mention or '?'} / {d.pest_mention or '?'} / {d.rate_text or '?'} {d.unit}".strip()
                held.append(HeldInstruction(reasons=tuple(reasons), evidence=evidence, summary=summary))
                continue
            assert d.rate_value is not None
            crop_id, pest_id = d.crop_candidates[0], d.pest_candidates[0]
            accepted.append(
                UseInstruction(
                    assertion_id=UseInstruction.make_id(evidence, d.product_id, crop_id, pest_id, d.method),
                    product_id=d.product_id,
                    crop_id=crop_id,
                    pest_id=pest_id,
                    market=d.market,
                    rate_text=d.rate_text,
                    rate_value=d.rate_value,
                    unit=d.unit,
                    method=d.method,
                    timing=d.timing,
                    qualifiers=tuple(Qualifier(m, d.footnotes.get(m)) for m in d.markers),
                    evidence=evidence,
                    passage_id=d.passage_id,
                    crop_mention=d.crop_mention,
                    pest_mention=d.pest_mention,
                    extraction_run=self._run_id,
                )
            )
        return accepted, held
