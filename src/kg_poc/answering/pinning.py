"""Release pinning: one request reads one release, and says why when that release cannot serve."""

from __future__ import annotations

from dataclasses import dataclass

from kg_poc.domain.answers import Answer, AnswerStatus
from kg_poc.domain.release import ReleaseStatus
from kg_poc.ports import EntityLookup, PassageRetriever, ReleaseReader


@dataclass(frozen=True, slots=True)
class Pin:
    """The release a question is pinned to, and why."""

    release_id: str
    notes: tuple[str, ...]


class ReleasePinner:
    """Chooses the release a request reads (the one asked for, or the active one) and checks every store has it."""

    def __init__(self, releases: ReleaseReader, entities: EntityLookup, passages: PassageRetriever) -> None:
        """Create the release pinner."""
        self._releases = releases
        self._entities = entities
        self._passages = passages

    def pin(self, release_id: str | None) -> Pin | Answer:
        """Return the release id to use, pinning to the active release when none is given."""
        record = self._releases.get(release_id) if release_id else self._releases.active()
        if record is None:
            reason = f"release {release_id} does not exist" if release_id else "no release is active yet (run seed)"
            return Answer("", AnswerStatus.EVIDENCE_UNAVAILABLE, release_id, notes=(reason,))
        rid = record.manifest.release_id
        missing = [
            name
            for name, ok in (("graph", self._entities.has_release(rid)), ("passages", self._passages.has_release(rid)))
            if not ok
        ]
        if missing:
            return Answer(
                "",
                AnswerStatus.EVIDENCE_UNAVAILABLE,
                rid,
                notes=(
                    f"release {rid} is not readable in: {', '.join(missing)}. "
                    "Not mixing evidence from another release.",
                ),
            )
        notes: tuple[str, ...] = ()
        if record.status is not ReleaseStatus.ACTIVE:
            notes = (f"Pinned to non-active release {rid} ({record.status.value}) for inspection.",)
        return Pin(rid, notes)
