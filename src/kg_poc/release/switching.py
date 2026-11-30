"""Move readers between releases: switch the pointer, roll back, discard.

The pointer switch is one write in the registry; readers that pinned the old release keep it for the whole answer. A
release whose artifacts are not readable in every store cannot be activated.
"""

from __future__ import annotations

import logging

from kg_poc.domain.release import ReleaseStatus
from kg_poc.ports import EntityLookup, GraphWriter, PassageRetriever, PassageWriter, ReleasePointer, ReleaseRecorder
from kg_poc.release.model import ReleaseError

log = logging.getLogger(__name__)


class ReleaseSwitcher:
    """Switches the active release in one transaction and can roll back."""

    def __init__(
        self,
        *,
        pointer: ReleasePointer,
        recorder: ReleaseRecorder,
        graph_reader: EntityLookup,
        passage_reader: PassageRetriever,
        graph_writer: GraphWriter,
        passage_writer: PassageWriter,
    ) -> None:
        """Create the release switcher."""
        self._pointer = pointer
        self._recorder = recorder
        self._graph_reader = graph_reader
        self._passage_reader = passage_reader
        self._graph_writer = graph_writer
        self._passage_writer = passage_writer

    def switch(self, release_id: str) -> str | None:
        """Make the release the active one and return the previous release id."""
        record = self._pointer.get(release_id)
        if record is None:
            raise ReleaseError(f"release {release_id} does not exist")
        if record.status not in (ReleaseStatus.VALIDATED, ReleaseStatus.RETIRED, ReleaseStatus.ACTIVE):
            raise ReleaseError(f"release {release_id} is {record.status.value}; only a validated release can serve")
        if not (self._graph_reader.has_release(release_id) and self._passage_reader.has_release(release_id)):
            raise ReleaseError(f"release {release_id} is not readable in every store; refusing to switch")
        previous = self._pointer.activate(release_id)
        log.info("activated %s (previous %s)", release_id, previous)
        return previous

    def rollback(self) -> tuple[str, str | None]:
        """Return to the previous release and return the ids involved."""
        target = self._pointer.previous()
        if target is None:
            raise ReleaseError("there is no previous release to roll back to")
        record = self._pointer.get(target)
        if record is not None and record.status is ReleaseStatus.DISCARDED:
            raise ReleaseError(f"cannot roll back: release {target} was discarded, so there is nothing to return to")
        return target, self.switch(target)

    def discard(self, release_id: str) -> None:
        """Discard a release that never went live."""
        record = self._pointer.get(release_id)
        if record is None:
            raise ReleaseError(f"release {release_id} does not exist")
        if record.status is ReleaseStatus.ACTIVE:
            raise ReleaseError("the active release cannot be discarded; switch or roll back first")
        self._graph_writer.delete_release(release_id)
        self._passage_writer.delete_release(release_id)
        self._recorder.set_status(release_id, ReleaseStatus.DISCARDED, "artifacts deleted")
