"""Wiring for the first slice: readers, the ingestion pipeline and the release gates."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from kg_poc.answering.service import QuestionAnswerer
from kg_poc.domain.model import Entity
from kg_poc.ingest.agreement import ApplianceNameAgreement
from kg_poc.ingest.dataset import FolderDataset
from kg_poc.ingest.extract.consolidate import FragmentConsolidator
from kg_poc.ingest.extract.tables import MarkdownTableExtractor
from kg_poc.ingest.interpret import RowInterpreter
from kg_poc.ingest.passages import SectionAndRowPassageBuilder
from kg_poc.ingest.pipeline import BuildResult, DraftValidator, IngestionPipeline
from kg_poc.ingest.readers.markdown import MarkdownReader
from kg_poc.ingest.readers.pdf import PdfTextReader
from kg_poc.ingest.readers.registry import ReaderRegistry
from kg_poc.ingest.resolve import VocabularyResolver
from kg_poc.ingest.validate import ContractValidator
from kg_poc.ports import (
    AssertionEvidence,
    DocumentReader,
    EntityResolver,
    GraphInspector,
    PassageRetriever,
    ReleaseCheck,
    TableExtractor,
)
from kg_poc.release.checks import (
    CheckFactory,
    DocumentCoverageCheck,
    EvidenceAlignmentCheck,
    GoldenQuestionsCheck,
    GraphIntegrityCheck,
    RetrievalVisibilityCheck,
    ReviewQueueCheck,
    load_golden,
)

DEFAULT_READERS: tuple[Callable[[], DocumentReader], ...] = (MarkdownReader, PdfTextReader)


def default_check_factories(
    inspector: GraphInspector, evidence: AssertionEvidence, passages: PassageRetriever, answerer: QuestionAnswerer
) -> list[CheckFactory]:
    """Return the factories for the standard release gates."""

    def golden(_build: BuildResult, dataset_dir: Path) -> ReleaseCheck:
        return GoldenQuestionsCheck(load_golden(dataset_dir / "golden.json"), answerer)

    return [
        lambda b, _d: DocumentCoverageCheck(b),
        lambda b, _d: ReviewQueueCheck(b),
        lambda b, _d: GraphIntegrityCheck(b, inspector),
        lambda _b, _d: EvidenceAlignmentCheck(inspector, evidence),
        lambda b, _d: RetrievalVisibilityCheck(b, passages),
        golden,
    ]


def build_pipeline(
    readers: Iterable[DocumentReader] | None = None,
    *,
    extractor: TableExtractor | None = None,
    validator: DraftValidator | None = None,
) -> IngestionPipeline:
    """Default pipeline. Pass readers, an extractor or a validator to swap one step; the rest stays the same."""

    def resolver_factory(entities: Iterable[Entity]) -> EntityResolver:
        return VocabularyResolver(entities)

    return IngestionPipeline(
        source=FolderDataset(),
        agreement=ApplianceNameAgreement(),
        readers=ReaderRegistry(readers if readers is not None else [r() for r in DEFAULT_READERS]),
        extractor=extractor if extractor is not None else MarkdownTableExtractor(),
        consolidator=FragmentConsolidator(),
        passage_builder=SectionAndRowPassageBuilder(),
        resolver_factory=resolver_factory,
        interpreter_factory=RowInterpreter,
        validator=validator if validator is not None else ContractValidator(),
    )
