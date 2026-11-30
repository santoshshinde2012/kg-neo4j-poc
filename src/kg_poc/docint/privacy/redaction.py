"""PII redaction.

A detector finds one kind of personal data; the redactor applies every registered detector, masks what they find,
and reports kinds and counts (never the values). The original text stays in the source file.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from kg_poc.docint.model import Block


@dataclass(frozen=True, slots=True)
class Span:
    """A matched stretch of text and what to replace it with."""

    start: int
    end: int
    replacement: str


class PiiDetector(Protocol):
    """Port for the PII detector."""

    @property
    def kind(self) -> str:
        """Return the kind of personal data this detector finds."""

    def find(self, text: str) -> list[Span]:
        """Entities whose name or any alias matches the text."""


class BlockRedactor(Protocol):
    """Port for the block redactor."""

    def redact(self, text: str) -> tuple[str, Counter[str]]:
        """Mask personal data in the text and count what was masked by kind."""

    def redact_blocks(self, blocks: Sequence[Block]) -> tuple[list[Block], Counter[str]]:
        """Mask personal data in every block and count what was masked by kind."""


_ROLES = """
info sales support contact admin office finance hr procurement legal accounts billing orders service help team
"""
ROLE_MAILBOXES = frozenset(_ROLES.split())
_EMAIL = re.compile(r"\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)\b")
_PHONE = re.compile(r"(?<![\w.])\+?\d(?:[ ()-]?\d){7,16}(?![\w])")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")


class EmailDetector:
    """A personal mailbox loses its name and keeps its domain; a role mailbox (sales@, info@) is a business contact."""

    kind = "email"

    def find(self, text: str) -> list[Span]:
        """Entities whose name or any alias matches the text."""
        return [
            Span(m.start(), m.end(), f"[email]@{m.group(2)}")
            for m in _EMAIL.finditer(text)
            if m.group(1).lower() not in ROLE_MAILBOXES
        ]


class PhoneDetector:
    """Finds phone numbers."""

    kind = "phone"

    def find(self, text: str) -> list[Span]:
        """Entities whose name or any alias matches the text."""
        out = []
        for m in _PHONE.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if 9 <= len(digits) <= 15 and (m.group(0).startswith(("+", "(")) or " " in m.group(0) or "-" in m.group(0)):
                out.append(Span(m.start(), m.end(), "[phone]"))
        return out


class NationalIdDetector:
    """The US social security number shape; other countries add a detector."""

    kind = "national_id"

    def find(self, text: str) -> list[Span]:
        """Entities whose name or any alias matches the text."""
        return [Span(m.start(), m.end(), "[national id]") for m in _SSN.finditer(text)]


def luhn_ok(digits: str) -> bool:
    """Return whether the digits pass the Luhn check of a card number."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
    return total % 10 == 0


class CardNumberDetector:
    """Finds payment card numbers that pass the Luhn check."""

    kind = "card"

    def find(self, text: str) -> list[Span]:
        """Entities whose name or any alias matches the text."""
        out = []
        for m in _CARD.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if 13 <= len(digits) <= 19 and luhn_ok(digits):
                out.append(Span(m.start(), m.end(), "[card number]"))
        return out


def iban_ok(value: str) -> bool:
    """Return whether the value passes the IBAN check."""
    compact = value.replace(" ", "")
    moved = compact[4:] + compact[:4]
    number = "".join(str(int(c, 36)) for c in moved)
    return int(number) % 97 == 1


class IbanDetector:
    """Finds bank account numbers (IBAN) that pass the checksum."""

    kind = "iban"

    def find(self, text: str) -> list[Span]:
        """Entities whose name or any alias matches the text."""
        return [Span(m.start(), m.end(), "[iban]") for m in _IBAN.finditer(text) if iban_ok(m.group(0))]


DEFAULT_PII_DETECTORS: tuple[type[PiiDetector], ...] = (
    EmailDetector,
    CardNumberDetector,
    IbanDetector,
    NationalIdDetector,
    PhoneDetector,
)


class PatternRedactor:
    """Applies the detectors in order; a span already masked is not masked again by a later detector."""

    def __init__(self, detectors: Iterable[PiiDetector]) -> None:
        """Create the pattern redactor."""
        self._detectors = tuple(detectors)

    def redact(self, text: str) -> tuple[str, Counter[str]]:
        """Mask personal data in the text and count what was masked by kind."""
        spans: list[tuple[Span, str]] = []
        for d in self._detectors:
            for s in d.find(text):
                if not any(s.start < o.end and o.start < s.end for o, _ in spans):
                    spans.append((s, d.kind))
        found: Counter[str] = Counter(kind for _, kind in spans)
        out = text
        for s, _ in sorted(spans, key=lambda t: -t[0].start):
            out = out[: s.start] + s.replacement + out[s.end :]
        return out, found

    def redact_blocks(self, blocks: Sequence[Block]) -> tuple[list[Block], Counter[str]]:
        """Mask personal data in every block and count what was masked by kind."""
        total: Counter[str] = Counter()
        out: list[Block] = []
        for b in blocks:
            text, c1 = self.redact(b.text)
            caption, c2 = self.redact(b.caption) if b.caption else (b.caption, Counter())
            rows = []
            for row in b.rows:
                cells = []
                for cell in row:
                    masked, c3 = self.redact(cell)
                    total.update(c3)
                    cells.append(masked)
                rows.append(tuple(cells))
            total.update(c1)
            total.update(c2)
            out.append(replace(b, text=text, caption=caption, rows=tuple(rows)))
        return out, total


class NoRedaction:
    """Redactor that masks nothing, for runs where masking is switched off."""

    def redact(self, text: str) -> tuple[str, Counter[str]]:
        """Mask personal data in the text and count what was masked by kind."""
        return text, Counter()

    def redact_blocks(self, blocks: Sequence[Block]) -> tuple[list[Block], Counter[str]]:
        """Mask personal data in every block and count what was masked by kind."""
        return list(blocks), Counter()
