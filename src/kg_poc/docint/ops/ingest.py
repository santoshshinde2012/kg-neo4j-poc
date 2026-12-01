"""Ingesting a folder: read it, store the build, check it, and record the run in the audit trail."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.model import CorpusBuild
from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.ops.principals import Resolves, unresolved_groups
from kg_poc.docint.ops.spend import NoSpendCap, SpendGuard
from kg_poc.docint.pipeline import DocIntPipeline
from kg_poc.docint.ports import DocStore


@dataclass(frozen=True, slots=True)
class IngestOutcome:
    """What one ingest produced and what the store looks like afterwards."""

    build: CorpusBuild
    counts: dict[str, int]
    next_links: int
    problems: list[str]
    unresolved: tuple[str, ...] = ()  # group rules no sign-in group grants (those documents stay closed to them)

    @property
    def ok(self) -> bool:
        """Documents were stored and no integrity rule is broken."""
        return bool(self.build.documents) and not self.problems


class IngestService:
    """Runs one ingest of a folder. The command line only parses arguments and prints the outcome."""

    def __init__(
        self,
        pipeline: DocIntPipeline,
        store: DocStore,
        auditor: Auditor,
        spend: SpendGuard | None = None,
        resolves: Resolves | None = None,
    ) -> None:
        """Create the ingest service. ``resolves`` says whether a source group is granted by some sign-in group."""
        self._resolves = resolves
        self._spend = spend or NoSpendCap()
        self._pipeline = pipeline
        self._store = store
        self._auditor = auditor

    def ingest(self, folder: Path) -> IngestOutcome:
        """Read the folder, store what was built, check the store and audit the run."""
        if not folder.is_dir():
            raise ValueError(f"'{folder}' is not a folder")
        entries = entries_from_folder(folder)
        self._spend.check(entries, "ingest")  # before anything is touched
        self._store.ensure_schema()
        started = time.perf_counter()
        build = self._pipeline.build(entries)
        self._store.write(build)
        unresolved = unresolved_groups((d.acl for d in build.documents), self._resolves)
        self._record(build, time.perf_counter() - started, len(entries), unresolved)
        counts, links, problems = self._store.counts(), self._store.next_links(), self._store.problems()
        return IngestOutcome(build, counts, links, problems, unresolved)

    def _record(self, build: CorpusBuild, seconds: float, files: int, unresolved: tuple[str, ...]) -> None:
        """Record an ingest in the audit trail and the metrics."""
        pages = sum(max((c.page for c in build.chunks if c.doc_id == d.id), default=1) for d in build.documents)
        self._auditor.log(
            "ingest",
            "corpus",
            files=files,
            documents=len(build.documents),
            rejected=len(build.rejected),
            rejected_types=dict(Counter(Path(r.path).suffix.lower() for r in build.rejected)),
            review=len(build.review),
            pages=pages,
            seconds=round(seconds, 3),
            unresolved=list(unresolved),
        )
