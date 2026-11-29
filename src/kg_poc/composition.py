"""Composition root: the only place that knows concrete classes. Everything else depends on ports.

To add a passage store, reader, extractor or release gate, register it here (or pass it in); core classes stay
unchanged. Unit tests build the same graph of objects with in-memory adapters through ``build_app``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import Protocol, cast

from neo4j import Driver

from kg_poc.adapters.clock import SystemClock
from kg_poc.adapters.memory_graph import InMemoryGraphStore
from kg_poc.adapters.memory_health import InMemoryHealthProbe
from kg_poc.adapters.memory_release import InMemoryReleaseRegistry
from kg_poc.adapters.neo4j_common import Neo4jSettings, open_driver
from kg_poc.adapters.neo4j_communities import Neo4jCommunityStore
from kg_poc.adapters.neo4j_docint import Neo4jDocStore
from kg_poc.adapters.neo4j_entities import Neo4jEntityStore
from kg_poc.adapters.neo4j_graph import Neo4jGraphStore
from kg_poc.adapters.neo4j_health import Neo4jHealthProbe
from kg_poc.adapters.neo4j_passages import Neo4jPassageStore
from kg_poc.adapters.neo4j_readonly import Neo4jReadOnlyRunner
from kg_poc.adapters.neo4j_release import Neo4jReleaseRegistry
from kg_poc.adapters.neo4j_search import Neo4jChunkSearcher
from kg_poc.adapters.neo4j_trace import TracingDriver
from kg_poc.answering.composer import TemplateAnswerComposer
from kg_poc.answering.evidence import EvidenceJoiner
from kg_poc.answering.intents import WhatDoesItSayHandler, WhichAppliancesHandler
from kg_poc.answering.names import NameResolver
from kg_poc.answering.pinning import ReleasePinner
from kg_poc.answering.router import PatternRouter
from kg_poc.answering.service import QuestionAnswerer
from kg_poc.answering.support import PassageSupportChecker
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.acl import ChainedAcl, FileSystemAcl, ManifestAcl
from kg_poc.docint.charts.chain import ChartChain
from kg_poc.docint.charts.ocr_paired import OcrPairedChart
from kg_poc.docint.charts.ollama import OllamaVisionChart
from kg_poc.docint.charts.ports import ChartInterpreter
from kg_poc.docint.frontdoor import (
    FrontDoor,
    IntakeCheck,
    MalwareSignatureCheck,
    PasswordProtectionCheck,
    SizeLimitCheck,
)
from kg_poc.docint.frontdoor.scanners import (
    ClamAvScanner,
    MalwareScanner,
    ScannerCheck,
    StubScanner,
    clamav_available,
)
from kg_poc.docint.graph.cache import CachedExtractor, FileExtractionCache
from kg_poc.docint.graph.checker import OntologyChecker
from kg_poc.docint.graph.communities.detect import LouvainDetector
from kg_poc.docint.graph.communities.memory_store import InMemoryCommunityStore
from kg_poc.docint.graph.communities.ports import CommunityStore
from kg_poc.docint.graph.communities.service import CommunityService, StoredCommunities
from kg_poc.docint.graph.communities.summarize import RuleSummarizer
from kg_poc.docint.graph.extractors.gazetteer import load_gazetteer
from kg_poc.docint.graph.extractors.llm import OllamaExtractor
from kg_poc.docint.graph.extractors.rules import RuleExtractor
from kg_poc.docint.graph.integrity import StoreIntegrity
from kg_poc.docint.graph.memory_store import InMemoryEntityStore
from kg_poc.docint.graph.ontology import ONTOLOGY
from kg_poc.docint.graph.ports import Extractor, GraphIntegrity, GraphReader, GraphWriter, ResolutionLayer
from kg_poc.docint.graph.refs import RegexReferenceLinker
from kg_poc.docint.graph.resolution.layers import (
    CandidatePairLayer,
    DecisionLayer,
    ExactNameLayer,
    JudgeLayer,
    LayeredResolver,
    ReviewLayer,
    RuleJudge,
    StrongIdLayer,
)
from kg_poc.docint.graph.service import GraphService
from kg_poc.docint.guards import DirectGuard, ProcessGuard
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.ocr.apple_vision import AppleVisionOcr
from kg_poc.docint.ocr.none import NoOcr
from kg_poc.docint.ocr.ports import OcrEngine
from kg_poc.docint.ocr.tesseract import TesseractOcr
from kg_poc.docint.ops.audit import Auditor, InMemoryAuditSink, JsonlAuditSink
from kg_poc.docint.ops.canary import CanaryRunner
from kg_poc.docint.ops.deletion import DeletionService
from kg_poc.docint.ops.feedback import FeedbackService
from kg_poc.docint.ops.gaps import GapLog, InMemoryGapLog, JsonlGapLog
from kg_poc.docint.ops.metrics import OpsMetrics
from kg_poc.docint.ops.observers import AuditingObserver, CompositeObserver, GapObserver
from kg_poc.docint.ops.regression import InMemoryLastGood, JsonLastGood, LastGoodStore
from kg_poc.docint.ops.reingest import Refresh, ReingestService
from kg_poc.docint.pdf.forms import FormExtractor
from kg_poc.docint.pdf.furniture import FurnitureExtractor
from kg_poc.docint.pdf.pictures import PictureExtractor, ScanExtractor
from kg_poc.docint.pdf.ports import ElementExtractor
from kg_poc.docint.pdf.reader import PdfBlockReader
from kg_poc.docint.pdf.tables import PdfTableExtractor
from kg_poc.docint.pdf.text import TextExtractor
from kg_poc.docint.pictures import PictureReader
from kg_poc.docint.pipeline import BlockReaderRegistry, DocIntPipeline
from kg_poc.docint.ports import BlockReader, DocStore, ReadGuard
from kg_poc.docint.privacy.redaction import DEFAULT_PII_DETECTORS, BlockRedactor, NoRedaction, PatternRedactor
from kg_poc.docint.qa.ambiguity import DocumentAmbiguity
from kg_poc.docint.qa.conflicts import VersionConflicts
from kg_poc.docint.qa.cypher import CountingHandler, RuleCypherPlanner
from kg_poc.docint.qa.evaluation import Asker
from kg_poc.docint.qa.focus import TitleFocus
from kg_poc.docint.qa.general import NoGeneral, OllamaGeneral
from kg_poc.docint.qa.handlers import BigPictureHandler, LinkedHandler, SheetHandler, SimpleFactHandler
from kg_poc.docint.qa.policy import LadderPolicy
from kg_poc.docint.qa.ports import (
    AnswerObserver,
    AnswerWriter,
    CommunityLookup,
    CypherRunner,
    GeneralKnowledge,
    PathHandler,
)
from kg_poc.docint.qa.rewriter import RuleRewriter
from kg_poc.docint.qa.router import RuleRouter
from kg_poc.docint.qa.service import DocQuestionAnswerer
from kg_poc.docint.qa.statistics import CorpusStatistics
from kg_poc.docint.qa.writer import ClaimChecker, ExtractiveWriter, OllamaWriter
from kg_poc.docint.readers.csv_reader import DelimitedTableReader
from kg_poc.docint.readers.docx import DocxReader
from kg_poc.docint.readers.epub import EpubReader
from kg_poc.docint.readers.html import HtmlReader
from kg_poc.docint.readers.image import ImageReader
from kg_poc.docint.readers.legacy import Converter, LibreOfficeConverter, TextutilConverter, legacy_readers
from kg_poc.docint.readers.markdown import MarkdownBlockReader
from kg_poc.docint.readers.odt import OdtReader
from kg_poc.docint.readers.pptx import PptxReader
from kg_poc.docint.readers.rtf import RtfReader
from kg_poc.docint.readers.structured import JsonReader, XmlReader
from kg_poc.docint.readers.text import TextBlockReader
from kg_poc.docint.readers.xlsx import XlsxReader
from kg_poc.docint.search import report as search_report
from kg_poc.docint.search.embedding import HashingChunkEmbedder, OllamaChunkEmbedder
from kg_poc.docint.search.evaluation import Variants
from kg_poc.docint.search.indexing import ChunkIndexer
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.ports import ChunkBackend, ChunkEmbedder, ChunkVectors, Retriever
from kg_poc.docint.search.rerank import OverlapReranker
from kg_poc.docint.search.retrievers import FusedRetriever, KeywordRetriever, RerankedRetriever, VectorRetriever
from kg_poc.docint.search.service import SearchService
from kg_poc.domain.model import Entity
from kg_poc.domain.trace import QueryTrace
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
    AnswerComposer,
    AssertionEvidence,
    Clock,
    DocumentReader,
    EntityResolver,
    GraphInspector,
    HealthProbe,
    PassageRetriever,
    PassageWriter,
    ReleaseCheck,
    ReleaseRegistry,
    Resettable,
    TableExtractor,
)
from kg_poc.release.candidates import CandidateBuilder, ManifestFactory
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
from kg_poc.release.manager import ReleaseManager
from kg_poc.release.switching import ReleaseSwitcher
from kg_poc.retrieval.memory_store import FilePassageStore, InMemoryPassageStore
from kg_poc.retrieval.scoring import EmbeddingScorer, HashingEmbedder, KeywordScorer


class PassageStore(PassageWriter, PassageRetriever, Resettable, Protocol):
    """Structural type for an adapter that implements both passage ports and reset."""


PassageStoreFactory = Callable[[Settings, Driver | None], PassageStore]


def _neo4j_fulltext(settings: Settings, driver: Driver | None) -> PassageStore:
    if driver is None:
        raise ValueError("the neo4j-fulltext passage store needs the neo4j backend")
    return Neo4jPassageStore(driver, settings.neo4j_database)


PASSAGE_STORES: dict[str, PassageStoreFactory] = {
    "neo4j-fulltext": _neo4j_fulltext,
    "file-keyword": lambda s, _d: FilePassageStore(s.state_dir / "passages", KeywordScorer()),
    "file-vector": lambda s, _d: FilePassageStore(s.state_dir / "passages", EmbeddingScorer(HashingEmbedder())),
    "memory-keyword": lambda _s, _d: InMemoryPassageStore(KeywordScorer()),
    "memory-vector": lambda _s, _d: InMemoryPassageStore(EmbeddingScorer(HashingEmbedder())),
}

DEFAULT_READERS: tuple[Callable[[], DocumentReader], ...] = (MarkdownReader, PdfTextReader)


def default_check_factories(
    inspector: GraphInspector, evidence: AssertionEvidence, passages: PassageRetriever, answerer: QuestionAnswerer
) -> list[CheckFactory]:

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


DEFAULT_BLOCK_READERS: tuple[Callable[[], BlockReader], ...] = (
    MarkdownBlockReader,
    TextBlockReader,
    DelimitedTableReader,
    JsonReader,
    XmlReader,
    HtmlReader,
    RtfReader,
    DocxReader,
    PptxReader,
    XlsxReader,
    OdtReader,
    EpubReader,
)


@dataclass
class GraphServices:
    """The entity graph: the service that builds it and the ports it is read, written and checked through."""

    service: GraphService
    reader: GraphReader
    writer: GraphWriter
    integrity: GraphIntegrity
    communities: CommunityService


@dataclass
class SearchServices:
    """Search over the stored chunks: the indexer that embeds them and the service that answers by mode."""

    indexer: ChunkIndexer
    service: SearchService
    variants: Variants  # the same strategies with and without the where-am-I line, for the measurement
    docs: DocStore


@dataclass
class QaServices:
    """Questions over the stored corpus: the answerer and what its router can reach."""

    answerer: DocQuestionAnswerer
    docs: DocStore


@dataclass
class OpsServices:
    """Running it: the audit trail, the gap log, feedback, metrics, canary questions, deletes, the last good run."""

    auditor: Auditor
    gaps: GapLog
    feedback: FeedbackService
    metrics: OpsMetrics
    canary: CanaryRunner
    deletion: DeletionService
    last_good: LastGoodStore
    clock: Clock
    reingest: ReingestService
    evaluator: Asker  # answers golden questions without writing to the audit trail or the gap log


@dataclass
class DocIntServices:
    """The article-shaped layer: a pipeline that builds a corpus, a store that keeps it, the entity graph, search."""

    store: DocStore
    pipeline: DocIntPipeline
    graph: GraphServices
    search: SearchServices
    qa: QaServices
    redactor: BlockRedactor
    ops: OpsServices


def extractor_for(settings: Settings) -> Extractor:
    """The rule extractor, or an Ollama model when KG_EXTRACT_MODEL is set (its answers are cached on disk)."""
    if settings.extract_model:
        model = OllamaExtractor(settings.ollama_url, settings.extract_model)
        return CachedExtractor(model, FileExtractionCache(settings.state_dir / "extraction-cache"))
    return RuleExtractor(load_gazetteer(settings.data_dir / "docint" / "vocabulary.json"))


def default_resolution_layers() -> list[ResolutionLayer]:
    """The five layers in order. A person's decision is applied right after the exact-name layer."""
    return [
        ExactNameLayer(),
        DecisionLayer(),
        StrongIdLayer(),
        CandidatePairLayer(),
        JudgeLayer(RuleJudge()),
        ReviewLayer(),
    ]


def build_graph_services(
    settings: Settings,
    docs: DocStore,
    store: Neo4jEntityStore | InMemoryEntityStore,
    community_store: CommunityStore,
    clock: Clock,
) -> GraphServices:
    service = GraphService(
        docs,
        store,
        store,
        extractor=extractor_for(settings),
        checker=OntologyChecker(ONTOLOGY),
        resolver=LayeredResolver(default_resolution_layers()),
        linker=RegexReferenceLinker(),
    )
    communities = CommunityService(store, docs, LouvainDetector(), RuleSummarizer(), store=community_store, clock=clock)
    return GraphServices(service, store, store, StoreIntegrity(docs, store, store), communities)


def embedder_for(settings: Settings) -> ChunkEmbedder:
    """The hashing embedder, or an Ollama embedding model when KG_EMBED_MODEL is set."""
    if settings.embed_model:
        return OllamaChunkEmbedder(settings.ollama_url, settings.embed_model)
    return HashingChunkEmbedder()


def retrievers_for(backend: ChunkBackend, embedder: ChunkEmbedder) -> dict[str, Retriever]:
    """Keyword, vector, both fused by reciprocal rank, and the fused list re-ranked."""
    keyword = KeywordRetriever(backend)
    vector = VectorRetriever(embedder, backend)
    hybrid = FusedRetriever([vector, keyword])
    return {
        "keyword": keyword,
        "vector": vector,
        "hybrid": hybrid,
        "rerank": RerankedRetriever(hybrid, OverlapReranker()),
    }


def build_search_services(settings: Settings, docs: DocStore, backend: ChunkBackend) -> SearchServices:
    embedder = embedder_for(settings)

    def variants(with_context: bool) -> dict[str, Retriever]:
        index = InMemoryChunkIndex(docs, use_context=with_context)
        chunks = [c for d in docs.documents() for c in docs.chunks(d.id) if not c.hidden]
        index.store({c.id: embedder.embed(c.indexed_text if with_context else c.text) for c in chunks})
        return retrievers_for(index, embedder)

    vectors: ChunkVectors = backend
    return SearchServices(
        ChunkIndexer(docs, vectors, embedder),
        SearchService(docs, retrievers_for(backend, embedder)),
        variants,
        docs,
    )


def build_ops_sinks(settings: Settings, clock: Clock) -> tuple[Auditor, GapLog, LastGoodStore]:
    """Files under the state folder when the data lives in Neo4j; memory otherwise, so tests leave nothing behind."""
    if settings.backend == "memory":
        return Auditor(InMemoryAuditSink(), clock), InMemoryGapLog(), InMemoryLastGood()
    folder = settings.state_dir / "ops"
    return (
        Auditor(JsonlAuditSink(folder / "audit.jsonl"), clock),
        JsonlGapLog(folder / "gaps.jsonl"),
        JsonLastGood(folder / "last-good.json"),
    )


def refresh_steps(graph: GraphServices, search: SearchServices) -> list[Refresh]:
    """What is rebuilt on top of the corpus after it changes: the entity graph, its communities, the search index."""

    def rebuild_graph() -> str:
        graph.writer.ensure_schema()
        counts = graph.service.build().counts()
        return f"entity graph rebuilt: {counts['Entity']} entities, {counts['Fact']} facts"

    def refresh_communities() -> str:
        return f"communities rebuilt: {len(graph.communities.refresh())}"

    def reindex() -> str:
        return "search index: " + search_report.index_summary(search.indexer.index_all())

    return [rebuild_graph, refresh_communities, reindex]


def build_ops_services(
    clock: Clock,
    parts: tuple[Auditor, GapLog, LastGoodStore],
    docs: DocStore,
    graph: GraphServices,
    evaluator: Asker,
    *,
    pipeline: DocIntPipeline,
    search: SearchServices,
) -> OpsServices:
    auditor, gaps, last_good = parts
    deletion = DeletionService(docs, graph.reader, graph.integrity, auditor, graph.communities)
    return OpsServices(
        auditor,
        gaps,
        FeedbackService(auditor, gaps, clock),
        OpsMetrics(docs, graph.reader, graph.integrity),
        CanaryRunner(evaluator, auditor),
        deletion,
        last_good,
        clock,
        ReingestService(docs, pipeline, auditor, refresh_steps(graph, search), remove=deletion.delete),
        evaluator,
    )


def build_qa_services(
    settings: Settings,
    docs: DocStore,
    graph: GraphServices,
    search: SearchServices,
    *,
    runner: CypherRunner | None,
    communities: CommunityLookup | None = None,
    observer: AnswerObserver | None = None,
) -> QaServices:
    """Every step of an answer is chosen here: router, one handler per path, writer, checker, policy."""
    writer: AnswerWriter = (
        OllamaWriter(settings.answer_model, settings.ollama_url) if settings.answer_model else ExtractiveWriter()
    )
    general: GeneralKnowledge = (
        OllamaGeneral(settings.answer_model, settings.ollama_url) if settings.answer_model else NoGeneral()
    )
    handlers: tuple[PathHandler, ...] = (
        SimpleFactHandler(docs, search.service),
        LinkedHandler(docs, search.service, graph.reader),
        CountingHandler(docs, RuleCypherPlanner(graph.reader), runner),
        SheetHandler(docs),
        BigPictureHandler(communities),
    )
    answerer = DocQuestionAnswerer(
        router=RuleRouter(),
        handlers=handlers,
        writer=writer,
        checker=ClaimChecker(),
        policy=LadderPolicy(),
        conflicts=VersionConflicts(),
        ambiguity=DocumentAmbiguity(),
        statistics=CorpusStatistics(docs),
        focus=TitleFocus(),
        rewriter=RuleRewriter(),
        general=general,
        observer=observer,
    )
    return QaServices(answerer, docs)


DEFAULT_INTAKE_CHECKS: tuple[Callable[[], IntakeCheck], ...] = (
    SizeLimitCheck,
    MalwareSignatureCheck,
    PasswordProtectionCheck,
)


OCR_ENGINES: dict[str, Callable[[], OcrEngine]] = {
    "tesseract": TesseractOcr,
    "apple-vision": AppleVisionOcr,
}


def ocr_for(settings: Settings) -> OcrEngine:
    """The engine named by KG_OCR; auto takes the first one that can run here, or none."""
    if settings.ocr_engine in OCR_ENGINES:
        return OCR_ENGINES[settings.ocr_engine]()
    if settings.ocr_engine == "auto":
        for factory in OCR_ENGINES.values():
            engine = factory()
            if engine.available():
                return engine
    return NoOcr()


def scanner_for(settings: Settings) -> MalwareScanner | None:
    """ClamAV when installed (auto) or demanded (clamav); the stub for tests; None keeps the signature check alone."""
    match settings.malware_scanner:
        case "clamav":
            return ClamAvScanner()
        case "stub":
            return StubScanner()
        case "auto" if clamav_available():
            return ClamAvScanner()
    return None


def redactor_for(settings: Settings) -> BlockRedactor:
    if settings.pii == "off":
        return NoRedaction()
    return PatternRedactor([d() for d in DEFAULT_PII_DETECTORS])


def chart_interpreters_for(settings: Settings) -> list[ChartInterpreter]:
    """A vision model first when one is configured, then OCR pairing."""
    found: list[ChartInterpreter] = []
    if settings.vision_model:
        found.append(OllamaVisionChart(settings.ollama_url, settings.vision_model))
    found.append(OcrPairedChart())
    return found


def pdf_extractors(pictures: PictureReader) -> list[ElementExtractor]:
    """Order matters: what an extractor claims is not read again by the next one."""
    return [
        FurnitureExtractor(),
        ScanExtractor(pictures),
        PdfTableExtractor(),
        TextExtractor(),
        PictureExtractor(pictures),
        FormExtractor(),
    ]


def picture_readers(pictures: PictureReader) -> list[BlockReader]:
    return [PdfBlockReader(pdf_extractors(pictures)), ImageReader(pictures)]


def build_docint_pipeline(
    readers: Iterable[BlockReader] | None = None,
    *,
    checks: Iterable[IntakeCheck] | None = None,
    guard: ReadGuard | None = None,
    ocr: OcrEngine | None = None,
    charts: Iterable[ChartInterpreter] | None = None,
    scanner: MalwareScanner | None = None,
    redactor: BlockRedactor | None = None,
    converters: Iterable[Converter] | None = None,
) -> DocIntPipeline:
    """The default corpus pipeline. Pass readers, front-door checks, a guard, an OCR engine or chart readers to swap
    a part; the rest stays."""
    pictures = PictureReader(ocr or NoOcr(), ChartChain(charts if charts is not None else [OcrPairedChart()]))
    if readers is None:
        modern = [r() for r in DEFAULT_BLOCK_READERS]
        found: Iterable[Converter] = (
            converters if converters is not None else [TextutilConverter(), LibreOfficeConverter()]
        )
        readers = [*modern, *picture_readers(pictures), *legacy_readers(modern, list(found))]
    return DocIntPipeline(
        BlockReaderRegistry(readers),
        FrontDoor(
            [
                *(checks if checks is not None else [c() for c in DEFAULT_INTAKE_CHECKS]),
                *([ScannerCheck(scanner)] if scanner is not None else []),
            ]
        ),
        guard,
        redactor=redactor,
        acl=ChainedAcl(ManifestAcl(), FileSystemAcl()),
    )


def read_guard_for(settings: Settings) -> ReadGuard:
    return ProcessGuard() if settings.read_guard == "process" else DirectGuard()


@dataclass
class App(AbstractContextManager["App"]):
    settings: Settings
    pipeline: IngestionPipeline
    releases: ReleaseManager
    registry: ReleaseRegistry
    answerer: QuestionAnswerer
    composer: AnswerComposer
    resettables: Sequence[Resettable]
    health: HealthProbe
    _closers: list[Callable[[], None]] = field(default_factory=list)
    docint: DocIntServices | None = None

    def reset(self) -> None:
        for r in self.resettables:
            r.reset_all()

    def close(self) -> None:
        for close in self._closers:
            close()

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self.close()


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


def build_app(
    settings: Settings,
    clock: Clock | None = None,
    *,
    pipeline: IngestionPipeline | None = None,
    extra_checks: Sequence[CheckFactory] = (),
    trace: QueryTrace | None = None,
) -> App:
    """Wire the app. ``pipeline`` swaps the ingestion steps; ``extra_checks`` appends release gates. ``trace`` records
    every Neo4j query the app runs (``ask --trace``).

    Settings are validated first (``ConfigError``). If wiring fails after the Neo4j driver was opened, the driver is
    closed before the error propagates, so a failed start never leaks a connection pool.
    """
    problems = settings.problems()
    if problems:
        raise ConfigError("invalid settings:\n  - " + "\n  - ".join(problems))
    driver: Driver | None = None
    try:
        if settings.backend == "neo4j":
            driver = open_driver(
                Neo4jSettings(
                    settings.neo4j_uri,
                    settings.neo4j_user,
                    settings.neo4j_password,
                    settings.neo4j_database,
                    settings.neo4j_connect_timeout,
                    settings.neo4j_connect_retries,
                    settings.neo4j_retry_seconds,
                )
            )
        used = cast("Driver", TracingDriver(driver, trace)) if driver is not None and trace is not None else driver
        return _wire(settings, used, clock or SystemClock(), pipeline, extra_checks)
    except BaseException:
        if driver is not None:
            driver.close()
        raise


def _wire(
    settings: Settings,
    driver: Driver | None,
    clock: Clock,
    pipeline: IngestionPipeline | None,
    extra_checks: Sequence[CheckFactory],
) -> App:
    closers: list[Callable[[], None]] = []
    health: HealthProbe
    if driver is not None:
        closers.append(driver.close)
        graph: Neo4jGraphStore | InMemoryGraphStore = Neo4jGraphStore(driver, settings.neo4j_database)
        registry: Neo4jReleaseRegistry | InMemoryReleaseRegistry = Neo4jReleaseRegistry(
            driver, clock, settings.neo4j_database
        )
        graph_name = "neo4j-graph"
        docs: DocStore = Neo4jDocStore(driver, settings.neo4j_database)
        entities: Neo4jEntityStore | InMemoryEntityStore = Neo4jEntityStore(driver, settings.neo4j_database)
        chunk_search: Neo4jChunkSearcher | InMemoryChunkIndex = Neo4jChunkSearcher(driver, settings.neo4j_database)
        health = Neo4jHealthProbe(driver, registry, settings.neo4j_database)
    else:
        graph = InMemoryGraphStore()
        registry = InMemoryReleaseRegistry(clock)
        graph_name = "memory-graph"
        docs = InMemoryDocStore()
        entities = InMemoryEntityStore()
        chunk_search = InMemoryChunkIndex(docs)
        health = InMemoryHealthProbe(registry)

    factory = PASSAGE_STORES.get(settings.passage_store)
    if factory is None:
        raise ValueError(f"unknown passage store '{settings.passage_store}'; known: {sorted(PASSAGE_STORES)}")
    passages = factory(settings, driver)

    evidence = EvidenceJoiner(passages, PassageSupportChecker())
    names = NameResolver(graph)
    answerer = QuestionAnswerer(
        router=PatternRouter(),
        pinner=ReleasePinner(registry, graph, passages),
        handlers=[
            WhichAppliancesHandler(names, entities=graph, guidance=graph, passages=passages, evidence=evidence),
            WhatDoesItSayHandler(names, graph, passages),
        ],
    )
    pipeline = pipeline if pipeline is not None else build_pipeline()
    manager = ReleaseManager(
        candidates=CandidateBuilder(
            builder=pipeline,
            manifests=ManifestFactory(clock, graph_name, settings.passage_store),
            graph_writer=graph,
            passage_writer=passages,
            recorder=registry,
            checks=[*default_check_factories(graph, evidence, passages, answerer), *extra_checks],
        ),
        switcher=ReleaseSwitcher(
            pointer=registry,
            recorder=registry,
            graph_reader=graph,
            passage_reader=passages,
            graph_writer=graph,
            passage_writer=passages,
        ),
        schemas=(graph, passages, registry),
    )
    community_store: CommunityStore = (
        Neo4jCommunityStore(driver, settings.neo4j_database) if driver is not None else InMemoryCommunityStore()
    )
    graph_services = build_graph_services(settings, docs, entities, community_store, clock)
    lookup = StoredCommunities(community_store)
    search_services = build_search_services(settings, docs, chunk_search)
    redactor = redactor_for(settings)
    docint_pipeline = build_docint_pipeline(
        guard=read_guard_for(settings),
        ocr=ocr_for(settings),
        charts=chart_interpreters_for(settings),
        scanner=scanner_for(settings),
        redactor=redactor,
    )
    sinks = build_ops_sinks(settings, clock)
    observer = CompositeObserver([AuditingObserver(sinks[0], redactor), GapObserver(sinks[1], clock, redactor)])
    qa = build_qa_services(
        settings,
        docs,
        graph_services,
        search_services,
        runner=Neo4jReadOnlyRunner(driver, settings.neo4j_database) if driver is not None else None,
        communities=lookup,
        observer=observer,
    )
    evaluator = build_qa_services(
        settings,
        docs,
        graph_services,
        search_services,
        runner=Neo4jReadOnlyRunner(driver, settings.neo4j_database) if driver is not None else None,
        communities=lookup,
    ).answerer
    return App(
        settings,
        pipeline,
        manager,
        registry,
        answerer,
        TemplateAnswerComposer(),
        (graph, passages, registry, chunk_search, entities, docs),
        health,
        closers,
        DocIntServices(
            docs,
            docint_pipeline,
            graph_services,
            search_services,
            qa,
            redactor,
            build_ops_services(
                clock, sinks, docs, graph_services, evaluator, pipeline=docint_pipeline, search=search_services
            ),
        ),
    )
