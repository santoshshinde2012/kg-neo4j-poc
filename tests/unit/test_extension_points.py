"""Every recipe under "Extending it" in docs/reference.md, proven by swapping one piece and running the real flow."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

import pytest

from kg_poc.adapters.clock import FixedClock
from kg_poc.composition import PASSAGE_STORES, App, build_app
from kg_poc.config import Settings
from kg_poc.domain.answers import AnswerStatus
from kg_poc.domain.extraction import InstructionDraft, TableFragment
from kg_poc.domain.model import Manual, Page
from kg_poc.domain.questions import UseContext
from kg_poc.domain.release import CheckResult
from kg_poc.ingest.extract.tables import MarkdownTableExtractor
from kg_poc.ingest.readers.markdown import MarkdownReader
from kg_poc.ingest.readers.pdf import PdfTextReader
from kg_poc.ingest.validate import DEFAULT_RULES, ContractValidator
from kg_poc.ports import DocumentReader
from kg_poc.retrieval.memory_store import FilePassageStore, InMemoryPassageStore
from kg_poc.retrieval.scoring import EmbeddingScorer, HashingEmbedder, KeywordScorer
from kg_poc.wiring.v1 import build_pipeline
from tests.helpers import V1

WHICH = "Which appliances can cook Chicken wings in Convection mode?"


def _memory_app(
    passage_store: str = "memory-keyword",
    *,
    state_dir: Path | None = None,
    **kwargs: object,
) -> App:
    settings = Settings(backend="memory", passage_store=passage_store, state_dir=state_dir or Settings().state_dir)
    return build_app(settings, FixedClock(), **kwargs)  # type: ignore[arg-type]


def _answers_which(app: App) -> set[str]:
    answer = app.answerer.answer(WHICH, UseContext())
    assert answer.status is AnswerStatus.ANSWERED
    return {f.instruction.appliance_id for f in answer.findings}


class CountingStore(InMemoryPassageStore):
    searches = 0

    def search(self, release_id: str, query: str, doc_version_ids: Sequence[str] | None, limit: int) -> list:  # type: ignore[type-arg]
        type(self).searches += 1
        return super().search(release_id, query, doc_version_ids, limit)


def test_a_new_passage_store_is_one_registry_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(PASSAGE_STORES, "memory-counting", lambda _s, _d: CountingStore(KeywordScorer()))
    CountingStore.searches = 0
    with _memory_app("memory-counting") as app:
        assert app.releases.publish(V1).activated
        assert _answers_which(app) == {"CO-450", "HO-600"}
    assert CountingStore.searches > 0, "the registered store served the reads"


class HostedEmbedderStandIn:
    """A stand-in for a hosted embedding model: it has its own dimensions and its own embed call."""

    dimensions = 128

    def __init__(self) -> None:
        self._inner = HashingEmbedder(self.dimensions)

    def embed(self, text: str) -> tuple[float, ...]:
        return self._inner.embed(text)


def test_a_hosted_embedder_plugs_into_the_file_store_recipe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setitem(
        PASSAGE_STORES,
        "file-myembed",
        lambda s, _d: FilePassageStore(s.state_dir / "passages", EmbeddingScorer(HostedEmbedderStandIn())),
    )
    with _memory_app("file-myembed", state_dir=tmp_path) as app:
        assert app.releases.publish(V1).activated
        assert _answers_which(app) == {"CO-450", "HO-600"}
    assert (tmp_path / "passages" / "R0001.json").is_file()


class FakeScanReader:
    """A new format: pretends to OCR the scanned PNG manual and returns one page without a settings table."""

    name = "fake-ocr"
    suffixes = frozenset({".png"})

    def read(self, path: Path) -> list[Page]:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:8]
        return [Page(1, f"Steam Oven 700 scan {digest}. No cooking table was recognized.", self.name)]


def test_a_new_reader_turns_an_unsupported_file_into_a_read_one() -> None:
    before = build_pipeline().build(V1).report
    assert [u.doc_version_id for u in before.unsupported] == ["MAN-700@1"]
    readers: list[DocumentReader] = [MarkdownReader(), PdfTextReader(), FakeScanReader()]
    after = build_pipeline(readers).build(V1).report
    assert after.unsupported == ()
    assert after.readers_used["MAN-700@1"] == "fake-ocr"
    assert "MAN-700@1" in after.documents_read


class RecordingExtractor:
    """A model-backed extractor stand-in: delegates to the rule-based parser and records what it saw."""

    def __init__(self) -> None:
        self.documents: list[str] = []
        self._inner = MarkdownTableExtractor()

    def extract(self, doc: Manual, pages: Sequence[Page]) -> list[TableFragment]:
        self.documents.append(doc.version_id)
        return self._inner.extract(doc, pages)


def test_a_new_extractor_is_passed_to_the_pipeline_and_the_release_still_validates() -> None:
    extractor = RecordingExtractor()
    with _memory_app(pipeline=build_pipeline(extractor=extractor)) as app:
        result = app.releases.publish(V1)
        assert result.activated, "consolidation, validation and the support check do not change"
        assert _answers_which(app) == {"CO-450", "HO-600"}
    assert extractor.documents == ["MAN-600@2", "MAN-450@1", "MAN-300@1"]


def test_a_new_validation_rule_holds_rows_without_touching_the_validator() -> None:
    def no_wire_rack(d: InstructionDraft) -> list[str]:
        return ["wire racks are not allowed in this test"] if d.accessory == "Wire rack" else []

    validator = ContractValidator([*DEFAULT_RULES, no_wire_rack])
    stricter = build_pipeline(validator=validator).build(V1)
    baseline = build_pipeline().build(V1)
    assert len(stricter.batch.instructions) < len(baseline.batch.instructions)
    assert all(u.accessory != "Wire rack" for u in stricter.batch.instructions)
    assert any("wire racks" in r for h in stricter.report.held_for_review for r in h.reasons)


class AlwaysFailingGate:
    name = "always-failing"

    def run(self, release_id: str) -> CheckResult:  # noqa: ARG002 - a gate that never passes
        return CheckResult(self.name, False, "this gate refuses every release")


def test_a_new_gate_is_one_factory_and_a_failing_one_blocks_activation() -> None:
    with _memory_app(extra_checks=[lambda _b, _d: AlwaysFailingGate()]) as app:
        result = app.releases.publish(V1)
        names = [r.name for r in result.validation.results]
        assert names[-1] == "always-failing"
        assert not result.activated
        assert app.registry.active() is None
