"""Re-ingest only what is new or changed.

Re-ingest: compare the files on disk with what is stored, read only what is new or changed, then refresh what is
built on top (graph, search index, community reports). A file that vanished is reported, and removed only on
request.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from kg_poc.docint.corpus import CorpusEntry
from kg_poc.docint.model import CorpusBuild
from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.ops.spend import NoSpendCap, SpendGuard
from kg_poc.docint.pipeline import DocIntPipeline
from kg_poc.docint.ports import DocStore

Refresh = Callable[[], str]  # one follow-up step; returns a line to print


@dataclass(frozen=True, slots=True)
class ReingestPlan:
    """What a re-ingest will read, skip and remove."""

    new: tuple[CorpusEntry, ...]
    changed: tuple[CorpusEntry, ...]
    unchanged: tuple[CorpusEntry, ...]
    missing: tuple[str, ...]  # stored document ids with no file in the folder

    @property
    def to_read(self) -> tuple[CorpusEntry, ...]:
        """Return the entries that need reading."""
        return (*self.new, *self.changed)


@dataclass(frozen=True, slots=True)
class ReingestResult:
    """What a re-ingest read, skipped and removed."""

    plan: ReingestPlan
    build: CorpusBuild | None
    refreshed: tuple[str, ...]
    removed: tuple[str, ...]


def _doc_id(entry: CorpusEntry) -> str:
    """Return the document id for a corpus entry."""
    return f"{entry.key}@{entry.version}"


def _sha256(entry: CorpusEntry) -> str:
    """Return the content hash of a corpus entry."""
    return hashlib.sha256(entry.path.read_bytes()).hexdigest()


class ReingestService:
    """Plans and runs a re-ingest of only what changed."""

    def __init__(
        self,
        docs: DocStore,
        pipeline: DocIntPipeline,
        auditor: Auditor,
        refresh: Sequence[Refresh] = (),
        *,
        remove: Callable[[str], object] | None = None,
        spend: SpendGuard | None = None,
    ) -> None:
        """Create the re-ingest service."""
        self._spend = spend or NoSpendCap()
        self._docs = docs
        self._pipeline = pipeline
        self._auditor = auditor
        self._refresh = tuple(refresh)
        self._remove = remove

    def plan(self, entries: Sequence[CorpusEntry]) -> ReingestPlan:
        """Plan what to read, skip and remove."""
        everything = self._docs.documents()
        stored = {d.id: d.sha256 for d in everything if d.parent_id is None}
        for d in everything:  # an archive is stored as the files inside it, each remembering the archive's hash
            archive = dict(d.metadata).get("archive_sha256")
            if d.parent_id and archive:
                stored[d.parent_id] = archive
        new, changed, same = [], [], []
        for entry in entries:
            known = stored.get(_doc_id(entry))
            if known is None:
                new.append(entry)
            elif known != _sha256(entry):
                changed.append(entry)
            else:
                same.append(entry)
        wanted = {_doc_id(e) for e in entries}
        missing = tuple(sorted(i for i in stored if i not in wanted))
        return ReingestPlan(tuple(new), tuple(changed), tuple(same), missing)

    def run(self, entries: Sequence[CorpusEntry], *, prune: bool = False, actor: str = "user") -> ReingestResult:
        """Re-read what changed and rebuild on top of it."""
        plan = self.plan(entries)
        self._spend.check(plan.to_read, "re-ingest")  # before anything is read or removed
        started = time.perf_counter()
        build: CorpusBuild | None = None
        refreshed: list[str] = []
        removed: list[str] = []
        if plan.to_read:
            build = self._pipeline.build(plan.to_read)
            self._docs.write(build)
        if prune and self._remove is not None:
            for doc_id in plan.missing:
                self._remove(doc_id)
                removed.append(doc_id)
        if (plan.to_read or removed) and self._docs.documents():  # nothing left means nothing to rebuild
            refreshed = [step() for step in self._refresh]
        self._auditor.log(
            "reingest",
            "corpus",
            actor=actor,
            new=len(plan.new),
            changed=len(plan.changed),
            unchanged=len(plan.unchanged),
            missing=len(plan.missing),
            removed=len(removed),
            seconds=round(time.perf_counter() - started, 3),
        )
        return ReingestResult(plan, build, tuple(refreshed), tuple(removed))


def render_plan(plan: ReingestPlan, *, dry_run: bool) -> str:
    """Format the re-ingest plan as text."""
    verb = "would read" if dry_run else "read"
    lines = [
        f"{verb} {len(plan.to_read)} file(s): {len(plan.new)} new, {len(plan.changed)} changed; "
        f"{len(plan.unchanged)} unchanged"
    ]
    lines += [f"  new      {e.path.name}  ({_doc_id(e)})" for e in plan.new]
    lines += [f"  changed  {e.path.name}  ({_doc_id(e)})" for e in plan.changed]
    lines += [f"  missing  {i}  (no file in the folder; --prune removes it)" for i in plan.missing]
    return "\n".join(lines)
