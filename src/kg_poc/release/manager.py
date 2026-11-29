"""Release manager: build a candidate beside the live release, validate it, switch the pointer, roll back.

This is an application release protocol, not a transaction across stores. Candidates are isolated because every
read is scoped by a pinned release id; the pointer switch is one write in the registry; readers that pinned the old
release keep it for the whole answer. A release whose artifacts are not readable in every store cannot be activated.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Protocol

from kg_poc.domain.ontology import SCHEMA_VERSION
from kg_poc.domain.release import ReleaseManifest, ReleaseStatus, ValidationReport
from kg_poc.ingest.pipeline import BuildResult
from kg_poc.ports import Clock, EntityLookup, GraphWriter, PassageRetriever, PassageWriter, ReleaseRegistry
from kg_poc.release.checks import CheckFactory
from kg_poc.release.faults import BuildFault

log = logging.getLogger(__name__)


class ReleaseError(RuntimeError):
    pass


class Builder(Protocol):
    def build(self, dataset_dir: Path) -> BuildResult: ...


@dataclass(frozen=True, slots=True)
class CandidateResult:
    manifest: ReleaseManifest
    build: BuildResult
    validation: ValidationReport
    activated: bool = False
    previous: str | None = None


class ReleaseManager:
    def __init__(
        self,
        *,
        builder: Builder,
        graph_writer: GraphWriter,
        graph_reader: EntityLookup,
        passage_writer: PassageWriter,
        passage_reader: PassageRetriever,
        registry: ReleaseRegistry,
        checks: Sequence[CheckFactory],
        clock: Clock,
        graph_store_name: str,
        passage_store_name: str,
    ) -> None:
        self._builder = builder
        self._graph_writer = graph_writer
        self._graph_reader = graph_reader
        self._passage_writer = passage_writer
        self._passage_reader = passage_reader
        self._registry = registry
        self._checks = tuple(checks)
        self._clock = clock
        self._graph_name = graph_store_name
        self._passage_name = passage_store_name

    def ensure_schema(self) -> None:
        self._graph_writer.ensure_schema()
        self._passage_writer.ensure_schema()
        self._registry.ensure_schema()

    def build_candidate(self, dataset_dir: Path, faults: Sequence[BuildFault] = ()) -> CandidateResult:
        build = self._builder.build(dataset_dir)
        for fault in faults:
            build = fault.apply(build)
        release_id = self._registry.next_release_id()
        manifest = ReleaseManifest(
            release_id=release_id,
            created_at=self._clock.now_iso(),
            schema_version=SCHEMA_VERSION,
            dataset=build.dataset + (f" (faults: {', '.join(f.name for f in faults)})" if faults else ""),
            graph_artifact=f"{self._graph_name}:{release_id}",
            passage_artifact=f"{self._passage_name}:{release_id}",
            documents={d.version_id: d.sha256 for d in build.batch.documents},
            counts={
                "instructions": len(build.batch.instructions),
                "passages": len(build.passages),
                "held_for_review": len(build.report.held_for_review),
                "unsupported": len(build.report.unsupported),
            },
        )
        self._registry.register(manifest)
        log.info("registered %s for dataset %s", release_id, manifest.dataset)
        try:
            self._graph_writer.write(release_id, build.batch)
            self._passage_writer.write(release_id, build.passages)
            report = ValidationReport(release_id, tuple(f(build, dataset_dir).run(release_id) for f in self._checks))
        except Exception:
            self._abandon(release_id)
            raise
        summary = "; ".join(f"{r.name}={'ok' if r.passed else 'FAIL'}" for r in report.results)
        log.info("validated %s: %s", release_id, summary)
        self._registry.set_status(
            release_id, ReleaseStatus.VALIDATED if report.passed else ReleaseStatus.FAILED, summary
        )
        return CandidateResult(manifest, build, report)

    def _abandon(self, release_id: str) -> None:
        """A build that stopped half way must not leave a candidate that looks usable: mark it failed and clear what
        was written. Clean-up errors are logged, never raised over the original error."""
        log.error("build of %s failed; marking it failed and removing partial artifacts", release_id)
        steps: tuple[Callable[[], object], ...] = (
            partial(self._graph_writer.delete_release, release_id),
            partial(self._passage_writer.delete_release, release_id),
            partial(self._registry.set_status, release_id, ReleaseStatus.FAILED, "build error; artifacts removed"),
        )
        for step in steps:
            try:
                step()
            except Exception:
                log.exception("clean-up step failed for %s", release_id)

    def publish(self, dataset_dir: Path, faults: Sequence[BuildFault] = ()) -> CandidateResult:
        result = self.build_candidate(dataset_dir, faults)
        if not result.validation.passed:
            return result
        previous = self.switch(result.manifest.release_id)
        return replace(result, activated=True, previous=previous)

    def switch(self, release_id: str) -> str | None:
        record = self._registry.get(release_id)
        if record is None:
            raise ReleaseError(f"release {release_id} does not exist")
        if record.status not in (ReleaseStatus.VALIDATED, ReleaseStatus.RETIRED, ReleaseStatus.ACTIVE):
            raise ReleaseError(f"release {release_id} is {record.status.value}; only a validated release can serve")
        if not (self._graph_reader.has_release(release_id) and self._passage_reader.has_release(release_id)):
            raise ReleaseError(f"release {release_id} is not readable in every store; refusing to switch")
        previous = self._registry.activate(release_id)
        log.info("activated %s (previous %s)", release_id, previous)
        return previous

    def rollback(self) -> tuple[str, str | None]:
        target = self._registry.previous()
        if target is None:
            raise ReleaseError("there is no previous release to roll back to")
        record = self._registry.get(target)
        if record is not None and record.status is ReleaseStatus.DISCARDED:
            raise ReleaseError(f"cannot roll back: release {target} was discarded, so there is nothing to return to")
        return target, self.switch(target)

    def discard(self, release_id: str) -> None:
        record = self._registry.get(release_id)
        if record is None:
            raise ReleaseError(f"release {release_id} does not exist")
        if record.status is ReleaseStatus.ACTIVE:
            raise ReleaseError("the active release cannot be discarded; switch or roll back first")
        self._graph_writer.delete_release(release_id)
        self._passage_writer.delete_release(release_id)
        self._registry.set_status(release_id, ReleaseStatus.DISCARDED, "artifacts deleted")
