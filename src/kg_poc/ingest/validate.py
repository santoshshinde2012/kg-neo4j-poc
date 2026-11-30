"""Contract validation: a draft becomes a published assertion only if every rule passes; otherwise it is held."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from kg_poc.domain.extraction import InstructionDraft
from kg_poc.domain.model import EvidenceRef, HeldInstruction, Qualifier, UseInstruction
from kg_poc.domain.ontology import ALLOWED_UNITS, REQUIRED_INSTRUCTION_FIELDS, TEMPERATURE_BOUNDS

Rule = Callable[[InstructionDraft], list[str]]


def required_fields(d: InstructionDraft) -> list[str]:
    """Return the problems with missing required fields."""
    values = {
        "appliance_id": d.appliance_id,
        "food_id": d.food_mention,
        "mode_id": d.mode_mention,
        "region": d.region,
        "temperature_text": d.temperature_text,
        "unit": d.unit,
        "accessory": d.accessory,
        "cook_time": d.cook_time,
        "passage_id": d.passage_id,
    }
    return [f"missing required field '{f}'" for f in REQUIRED_INSTRUCTION_FIELDS if not values[f]]


def unique_entities(d: InstructionDraft) -> list[str]:
    """Return the problems with names that match more than one entity."""
    out: list[str] = []
    for manual, mention, found in (
        ("food", d.food_mention, d.food_candidates),
        ("mode", d.mode_mention, d.mode_candidates),
    ):
        if mention and not found:
            out.append(f"{manual} '{mention}' is not in the governed vocabulary")
        elif len(found) > 1:
            out.append(f"{manual} '{mention}' matches several entities {list(found)}")
    return out


def unit_and_range(d: InstructionDraft) -> list[str]:
    """Return the problems with units and value ranges."""
    if d.unit and d.unit not in ALLOWED_UNITS:
        return [f"unit '{d.unit}' is not in the contract {sorted(ALLOWED_UNITS)}"]
    if d.temperature_text and d.temperature_value is None:
        return [f"temperature '{d.temperature_text}' is not a single number"]
    if d.temperature_value is not None and d.unit in TEMPERATURE_BOUNDS:
        low, high = TEMPERATURE_BOUNDS[d.unit]
        if not low <= d.temperature_value <= high:
            return [f"temperature {d.temperature_value} {d.unit} is outside the plausible range {low}-{high}"]
    return []


def qualifiers_resolved(d: InstructionDraft) -> list[str]:
    """Return the problems with qualifiers that match no entity."""
    return [
        f"footnote {m} is cited but its text was not found in the table's pages"
        for m in d.markers
        if not d.footnotes.get(m)
    ]


DEFAULT_RULES: tuple[Rule, ...] = (required_fields, unique_entities, unit_and_range, qualifiers_resolved)


class ContractValidator:
    """Open for extension: pass extra rules; the validator itself does not change."""

    def __init__(self, rules: Sequence[Rule] = DEFAULT_RULES, run_id: str = "rules-v1") -> None:
        """Create the contract validator."""
        self._rules = tuple(rules)
        self._run_id = run_id

    def validate(self, drafts: Sequence[InstructionDraft]) -> tuple[list[UseInstruction], list[HeldInstruction]]:
        """Check the drafts against the contract and keep only the valid instructions."""
        accepted: list[UseInstruction] = []
        held: list[HeldInstruction] = []
        for d in drafts:
            evidence = EvidenceRef(d.doc_version_id, d.sha256, d.page, d.section, d.row)
            reasons = [r for rule in self._rules for r in rule(d)]
            if reasons:
                summary = (
                    f"{d.food_mention or '?'} / {d.mode_mention or '?'} / {d.temperature_text or '?'} {d.unit}".strip()
                )
                held.append(HeldInstruction(reasons=tuple(reasons), evidence=evidence, summary=summary))
                continue
            assert d.temperature_value is not None
            food_id, mode_id = d.food_candidates[0], d.mode_candidates[0]
            accepted.append(
                UseInstruction(
                    assertion_id=UseInstruction.make_id(evidence, d.appliance_id, food_id, mode_id, d.accessory),
                    appliance_id=d.appliance_id,
                    food_id=food_id,
                    mode_id=mode_id,
                    region=d.region,
                    temperature_text=d.temperature_text,
                    temperature_value=d.temperature_value,
                    unit=d.unit,
                    accessory=d.accessory,
                    cook_time=d.cook_time,
                    qualifiers=tuple(Qualifier(m, d.footnotes.get(m)) for m in d.markers),
                    evidence=evidence,
                    passage_id=d.passage_id,
                    food_mention=d.food_mention,
                    mode_mention=d.mode_mention,
                    extraction_run=self._run_id,
                )
            )
        return accepted, held
