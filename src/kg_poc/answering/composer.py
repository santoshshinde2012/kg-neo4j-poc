"""Deterministic answer rendering. Plain text for people, JSON for tools and tests."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from kg_poc.domain.answers import Answer, AnswerStatus, Finding


def _qualifiers(f: Finding) -> str:
    """Format a finding's qualifiers, such as region or accessory, as text."""
    parts = [f"{q.marker}: {q.text}" for q in f.instruction.qualifiers if q.text]
    return f" [{'; '.join(parts)}]" if parts else ""


def _findings(answer: Answer) -> list[str]:
    """The supported findings, with the temperature only when it was asked for and may be shown."""
    if not answer.findings:
        return []
    show_temperature = answer.temperature_requested and answer.status in (
        AnswerStatus.ANSWERED,
        AnswerStatus.NEEDS_CONTEXT,
    )
    lines = [
        "Conditional manual entries (no temperature is stated until the missing context is given):"
        if answer.status is AnswerStatus.NEEDS_CONTEXT
        else "Supported findings:"
    ]
    for f in answer.findings:
        u = f.instruction
        where = f.citation.evidence.short() if f.citation else u.evidence.short()
        if show_temperature:
            lines.append(
                f"  - {f.appliance_name}: {u.temperature_text} {u.unit}, {u.accessory}, "
                f"cook time '{u.cook_time}', region {u.region}{_qualifiers(f)}  <{where}>"
            )
        else:
            lines.append(f"  - {f.appliance_name} (region {u.region}, {u.accessory})  <{where}>")
    return lines


def _withheld(answer: Answer) -> list[str]:
    """The findings held back because their passage did not support them."""
    if not answer.withheld:
        return []
    return [
        "Withheld (graph assertion not supported by its passage):",
        *(
            f"  - {f.appliance_name} {f.instruction.evidence.short()}: " + "; ".join(f.support.failures)
            for f in answer.withheld
        ),
    ]


def _missing_context(answer: Answer) -> list[str]:
    """What the person still has to say before a temperature can be given."""
    return ["Missing context:", *(f"  - {m}" for m in answer.missing_context)] if answer.missing_context else []


def _candidates(answer: Answer) -> list[str]:
    """The appliances a name might mean."""
    if not answer.candidates:
        return []
    return ["Candidates:", *(f"  - '{name}': {', '.join(options)}" for name, options in answer.candidates.items())]


def _passages(answer: Answer) -> list[str]:
    """The quoted passages, when there are citations but no findings."""
    if not answer.citations or answer.findings:
        return []
    return [
        "Passages:",
        *(f"  - <{c.evidence.short()}> {c.quote[:220]}{'...' if len(c.quote) > 220 else ''}" for c in answer.citations),
    ]


def _notes(answer: Answer) -> list[str]:
    """Notes, then the sources that could not be checked."""
    return [*(f"Note: {n}" for n in answer.notes), *(f"Unchecked: {u}" for u in answer.unchecked_sources)]


# The sections of the text, in the order they are printed. Add a section by adding a function here.
SECTIONS: tuple[Callable[[Answer], list[str]], ...] = (
    _findings,
    _withheld,
    _missing_context,
    _candidates,
    _passages,
    _notes,
)


class TemplateAnswerComposer:
    """Turns an answer into fixed, plain text with its status, findings and citations."""

    def render(self, answer: Answer) -> str:
        """Turn an answer into the text shown to the user."""
        lines = [f"Q: {answer.question}", f"Status: {answer.status.value} (release {answer.release_id or '-'})"]
        for section in SECTIONS:
            lines.extend(section(answer))
        return "\n".join(lines)


def answer_to_json(answer: Answer) -> str:
    """Serialize an answer as indented JSON."""

    def default(value: Any) -> Any:
        return value.value if hasattr(value, "value") else str(value)

    return json.dumps(asdict(answer), default=default, indent=2, sort_keys=True)
