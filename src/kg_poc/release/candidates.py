"""Build a candidate beside the live release and validate it.

A build that stops half way is marked failed and its artifacts are removed, so it never looks usable.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path

from kg_poc.domain.ontology import SCHEMA_VERSION
from kg_poc.domain.release import ReleaseManifest, ReleaseStatus, ValidationReport
from kg_poc.ingest.pipeline import BuildResult
from kg_poc.ports import Clock, GraphWriter, PassageWriter, ReleaseRecorder
from kg_poc.release.checks import CheckFactory
from kg_poc.release.faults import BuildFault
from kg_poc.release.model import Builder, CandidateResult

log = logging.getLogger(__name__)


class ManifestFactory:
    """Describes a build: where its artifacts live, which documents went in, and how many things came out."""

    def __init__(self, clock: Clock, graph_store_name: str, passage_store_name: str) -> None:
        """Create the manifest factory."""
        self._clock = clock
        self._graph_name = graph_store_name
        self._passage_name = passage_store_name

    def create(self, release_id: str, build: BuildResult, faults: Sequence[BuildFault]) -> ReleaseManifest:
        """Create the release manifest for a build."""
        return ReleaseManifest(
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


class CandidateBuilder:
    """Builds a release candidate: data, manifest and fault injection."""

    def __init__(
        self,
        *,
        builder: Builder,
        manifests: ManifestFactory,
        graph_writer: GraphWriter,
        passage_writer: PassageWriter,
        recorder: ReleaseRecorder,
        checks: Sequence[CheckFactory],
    ) -> None:
        """Create the candidate builder."""
        self._builder = builder
        self._manifests = manifests
        self._graph_writer = graph_writer
        self._passage_writer = passage_writer
        self._recorder = recorder
        self._checks = tuple(checks)

    def build(self, dataset_dir: Path, faults: Sequence[BuildFault] = ()) -> CandidateResult:
        """Build a release candidate from a dataset folder."""
        build = self._builder.build(dataset_dir)
        for fault in faults:
            build = fault.apply(build)
        release_id = self._recorder.next_release_id()
        manifest = self._manifests.create(release_id, build, faults)
        self._recorder.register(manifest)
        log.info("registered %s for dataset %s", release_id, manifest.dataset)
        try:
            self._graph_writer.write(release_id, build.batch)
            self._passage_writer.write(release_id, build.passages)
            report = ValidationReport(release_id, tuple(f(build, dataset_dir).run(release_id) for f in self._checks))
        except Exception:  # any build or check failure abandons the half-written release, then re-raises
            self._abandon(release_id)
            raise
        summary = "; ".join(f"{r.name}={'ok' if r.passed else 'FAIL'}" for r in report.results)
        log.info("validated %s: %s", release_id, summary)
        self._recorder.set_status(
            release_id, ReleaseStatus.VALIDATED if report.passed else ReleaseStatus.FAILED, summary
        )
        return CandidateResult(manifest, build, report)

    def _abandon(self, release_id: str) -> None:
        """Mark the build failed and clear what was written.

        Clean-up errors are logged, never raised over the original error.
        """
        log.error("build of %s failed; marking it failed and removing partial artifacts", release_id)
        steps: tuple[Callable[[], object], ...] = (
            partial(self._graph_writer.delete_release, release_id),
            partial(self._passage_writer.delete_release, release_id),
            partial(self._recorder.set_status, release_id, ReleaseStatus.FAILED, "build error; artifacts removed"),
        )
        for step in steps:
            try:
                step()
            except Exception:  # keep running the remaining clean-up steps; the failure is logged
                log.exception("clean-up step failed for %s", release_id)
