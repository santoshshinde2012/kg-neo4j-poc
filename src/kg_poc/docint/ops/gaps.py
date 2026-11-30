"""The gap log: every "I could not answer" and every reported wrong answer, with a reason, and a weekly review."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from kg_poc.docint.qa.model import Cause, DocAnswer, Rung


class GapReason(StrEnum):
    """The gap reason values."""

    NOT_IN_DOCUMENTS = "not in the documents"
    SEARCH_MISSED = "search missed it"
    DOCUMENTS_DISAGREE = "documents disagree"
    UNCLEAR_QUESTION = "unclear question"
    LOW_QUALITY_SOURCE = "low-quality source"
    REPORTED = "reported by a person"


_BY_CAUSE = {
    Cause.NOT_IN_DOCUMENTS: GapReason.NOT_IN_DOCUMENTS,
    Cause.SEARCH_MISSED: GapReason.SEARCH_MISSED,
    Cause.DOCUMENTS_DISAGREE: GapReason.DOCUMENTS_DISAGREE,
    Cause.UNCLEAR: GapReason.UNCLEAR_QUESTION,
    Cause.NOT_ALLOWED: GapReason.NOT_IN_DOCUMENTS,  # the person sees the same reply as "not found"
}


def reason_for(answer: DocAnswer) -> GapReason | None:
    """Why this answer is a gap, or None when it is not one."""
    if answer.cause is not None:
        return _BY_CAUSE[answer.cause]
    if any("check the page image" in w for w in answer.warnings):
        return GapReason.LOW_QUALITY_SOURCE
    if answer.rung is Rung.DECLINE:
        return GapReason.NOT_IN_DOCUMENTS
    return None


@dataclass(frozen=True, slots=True)
class GapEntry:
    """One question the system could not answer well."""

    id: str
    at: str
    question: str
    reason: GapReason
    answer_id: str = ""
    note: str = ""
    status: str = "open"  # open or closed


class GapLog(Protocol):
    """Port for the gap log."""

    def add(self, entry: GapEntry) -> None:
        """Add an entry."""

    def entries(self) -> list[GapEntry]:
        """Return every entry."""

    def close(self, entry_id: str) -> bool:
        """Close an entry and return whether it was found."""


class InMemoryGapLog:
    """In-memory gap log, for tests and the offline demo."""

    def __init__(self) -> None:
        """Create the in-memory gap log."""
        self._entries: list[GapEntry] = []

    def add(self, entry: GapEntry) -> None:
        """Add an entry."""
        self._entries.append(entry)

    def entries(self) -> list[GapEntry]:
        """Return every entry."""
        return list(self._entries)

    def close(self, entry_id: str) -> bool:
        """Close an entry and return whether it was found."""
        for i, e in enumerate(self._entries):
            if e.id == entry_id and e.status == "open":
                self._entries[i] = replace(e, status="closed")
                return True
        return False


class JsonlGapLog:
    """JSON Lines gap log."""

    def __init__(self, path: Path) -> None:
        """Create the JSON Lines gap log."""
        self._path = path

    def add(self, entry: GapEntry) -> None:
        """Add an entry."""
        self._write([*self.entries(), entry])

    def entries(self) -> list[GapEntry]:
        """Return every entry."""
        if not self._path.is_file():
            return []
        rows = [json.loads(line) for line in self._path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return [GapEntry(**{**r, "reason": GapReason(r["reason"])}) for r in rows]

    def close(self, entry_id: str) -> bool:
        """Close an entry and return whether it was found."""
        entries = self.entries()
        for i, e in enumerate(entries):
            if e.id == entry_id and e.status == "open":
                entries[i] = replace(e, status="closed")
                self._write(entries)
                return True
        return False

    def _write(self, entries: Sequence[GapEntry]) -> None:
        """Rewrite the log file with the given entries."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        lines = (json.dumps(_row(e), sort_keys=True) for e in entries)
        self._path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _row(e: GapEntry) -> dict[str, str]:
    """Map a gap entry to its JSON row."""
    return {
        "id": e.id,
        "at": e.at,
        "question": e.question,
        "reason": e.reason.value,
        "answer_id": e.answer_id,
        "note": e.note,
        "status": e.status,
    }


def weekly_review(entries: Sequence[GapEntry], now_iso: str, days: int = 7) -> str:
    """Open gaps from the last week, by reason, with the questions asked more than once at the top."""
    since = datetime.fromisoformat(now_iso) - timedelta(days=days)
    recent = [e for e in entries if datetime.fromisoformat(e.at) >= since]
    open_ = [e for e in recent if e.status == "open"]
    lines = [f"Gap review for the last {days} days: {len(recent)} gap(s), {len(open_)} open", ""]
    by_reason = Counter(e.reason for e in open_)
    lines += [f"  {n:>3}  {reason.value}" for reason, n in by_reason.most_common()] or ["  nothing open"]
    repeated = Counter(e.question.lower() for e in open_)
    top = [(q, n) for q, n in repeated.most_common(5) if n > 1]
    if top:
        lines += ["", "Asked more than once (add or fix a document):", *(f"  {n}x  {q}" for q, n in top)]
    lines += ["", "Items:"]
    lines += [
        f"  {e.id}  [{e.reason.value}]  {e.question}" + ("  (closed)" if e.status == "closed" else "") for e in recent
    ]
    return "\n".join(lines)
