"""Deterministic answer rendering. Plain text for people, JSON for tools and tests."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from kg_poc.domain.answers import Answer, AnswerStatus, Finding


def _qualifiers(f: Finding) -> str:
    """Format a finding's qualifiers, such as region or accessory, as text."""
    parts = [f"{q.marker}: {q.text}" for q in f.instruction.qualifiers if q.text]
    return f" [{'; '.join(parts)}]" if parts else ""


class TemplateAnswerComposer:
    """Turns an answer into fixed, plain text with its status, findings and citations."""

    def render(self, answer: Answer) -> str:
        """Turn an answer into the text shown to the user."""
        lines = [f"Q: {answer.question}", f"Status: {answer.status.value} (release {answer.release_id or '-'})"]
        show_temperature = answer.temperature_requested and answer.status in (
            AnswerStatus.ANSWERED,
            AnswerStatus.NEEDS_CONTEXT,
        )
        if answer.findings:
            heading = (
                "Conditional manual entries (no temperature is stated until the missing context is given):"
                if answer.status is AnswerStatus.NEEDS_CONTEXT
                else "Supported findings:"
            )
            lines.append(heading)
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
        if answer.withheld:
            lines.append("Withheld (graph assertion not supported by its passage):")
            for f in answer.withheld:
                lines.append(
                    f"  - {f.appliance_name} {f.instruction.evidence.short()}: " + "; ".join(f.support.failures)
                )
        if answer.missing_context:
            lines.append("Missing context:")
            lines.extend(f"  - {m}" for m in answer.missing_context)
        if answer.candidates:
            lines.append("Candidates:")
            for name, options in answer.candidates.items():
                lines.append(f"  - '{name}': {', '.join(options)}")
        if answer.citations and not answer.findings:
            lines.append("Passages:")
            for c in answer.citations:
                lines.append(f"  - <{c.evidence.short()}> {c.quote[:220]}{'...' if len(c.quote) > 220 else ''}")
        lines.extend(f"Note: {n}" for n in answer.notes)
        lines.extend(f"Unchecked: {u}" for u in answer.unchecked_sources)
        return "\n".join(lines)


def answer_to_json(answer: Answer) -> str:
    """Serialize an answer as indented JSON."""

    def default(value: Any) -> Any:
        return value.value if hasattr(value, "value") else str(value)

    return json.dumps(asdict(answer), default=default, indent=2, sort_keys=True)
