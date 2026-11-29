"""Community, report and build records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Community:
    id: str
    title: str
    summary: str
    members: tuple[str, ...]  # entity ids
    doc_ids: tuple[str, ...]  # the documents the members were found in
    built_at: str = ""

    @property
    def size(self) -> int:
        return len(self.members)
