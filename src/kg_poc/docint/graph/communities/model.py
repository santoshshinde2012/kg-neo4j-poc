"""Community, report and build records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Community:
    """A group of densely linked entities with its report."""

    id: str
    title: str
    summary: str
    members: tuple[str, ...]  # entity ids
    doc_ids: tuple[str, ...]  # the documents the members were found in
    built_at: str = ""

    @property
    def size(self) -> int:
        """Return the number of members."""
        return len(self.members)
