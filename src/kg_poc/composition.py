"""Composition root: the only place that knows concrete classes. Everything else depends on ports.

To add a passage store, reader, extractor or release gate, register it here (or pass it in); core classes stay
unchanged. Unit tests build the same graph of objects with in-memory adapters through ``build_app``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from types import TracebackType
from typing import Protocol, cast

from neo4j import Driver

from kg_poc import telemetry
from kg_poc.adapters.clock import SystemClock
from kg_poc.adapters.docint import ollama_http
from kg_poc.adapters.memory_graph import InMemoryGraphStore
from kg_poc.adapters.memory_health import InMemoryHealthProbe
from kg_poc.adapters.memory_release import InMemoryReleaseRegistry
from kg_poc.adapters.neo4j_common import Neo4jSettings, open_driver
from kg_poc.adapters.neo4j_communities import Neo4jCommunityStore
from kg_poc.adapters.neo4j_docint import Neo4jDocStore
from kg_poc.adapters.neo4j_entities import Neo4jEntityStore
from kg_poc.adapters.neo4j_graph import Neo4jGraphStore
from kg_poc.adapters.neo4j_health import Neo4jHealthProbe
from kg_poc.adapters.neo4j_leiden import Neo4jLeidenDetector
from kg_poc.adapters.neo4j_passages import Neo4jPassageStore
from kg_poc.adapters.neo4j_readonly import Neo4jReadOnlyRunner, ReadOnlyDriver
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
from kg_poc.docint.access import AccessGuard, AclPolicy
from kg_poc.docint.graph.communities.detect import LouvainDetector
from kg_poc.docint.graph.communities.memory_store import InMemoryCommunityStore
from kg_poc.docint.graph.communities.ports import CommunityDetector, CommunityStore
from kg_poc.docint.graph.communities.service import StoredCommunities
from kg_poc.docint.graph.memory_store import InMemoryEntityStore
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.ops.access_audit import AuditingAccess
from kg_poc.docint.ops.observers import AuditingObserver, CompositeObserver, GapObserver
from kg_poc.docint.ports import DocStore
from kg_poc.docint.qa.ports import AnswerObserver, CypherRunner
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.ports import ChunkBackend
from kg_poc.domain.trace import QueryTrace
from kg_poc.ingest.pipeline import IngestionPipeline
from kg_poc.ports import (
    AnswerComposer,
    Clock,
    EntityLookup,
    GraphInspector,
    GraphWriter,
    GuidanceQuery,
    HealthProbe,
    PassageRetriever,
    PassageWriter,
    ReleaseRegistry,
    Resettable,
)
from kg_poc.release.candidates import CandidateBuilder, ManifestFactory
from kg_poc.release.checks import (
    CheckFactory,
)
from kg_poc.release.manager import ReleaseManager
from kg_poc.release.switching import ReleaseSwitcher
from kg_poc.retrieval.memory_store import FilePassageStore, InMemoryPassageStore
from kg_poc.retrieval.scoring import EmbeddingScorer, HashingEmbedder, KeywordScorer
from kg_poc.wiring.auth import group_resolver
from kg_poc.wiring.docint import DocIntServices
from kg_poc.wiring.docint_graph import EntityStore, build_graph_services
from kg_poc.wiring.docint_ingest import (
    build_docint_pipeline,
    chart_interpreters_for,
    contextualizer_for,
    ocr_for,
    read_guard_for,
    redactor_for,
    scanner_for,
)
from kg_poc.wiring.docint_models import model_kit_for
from kg_poc.wiring.docint_ops import build_ops_services, build_ops_sinks
from kg_poc.wiring.docint_qa import QaServices, build_qa_services
from kg_poc.wiring.docint_search import build_search_services
from kg_poc.wiring.v1 import build_pipeline, default_check_factories


class PassageStore(PassageWriter, PassageRetriever, Resettable, Protocol):
    """Structural type for an adapter that implements both passage ports and reset."""


PassageStoreFactory = Callable[[Settings, Driver | None], PassageStore]


def _neo4j_fulltext(settings: Settings, driver: Driver | None) -> PassageStore:
    """Build the Neo4j passage store with its full-text index."""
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


@dataclass
class App(AbstractContextManager["App"]):
    """The wired application: stores, services and checks behind one object."""

    settings: Settings
    pipeline: IngestionPipeline
    releases: ReleaseManager
    registry: ReleaseRegistry
    answerer: QuestionAnswerer
    composer: AnswerComposer
    resettables: Sequence[Resettable]
    health: HealthProbe
    docint: DocIntServices
    _closers: list[Callable[[], None]] = field(default_factory=list)

    def reset(self) -> None:
        """Delete all data in every store."""
        for r in self.resettables:
            r.reset_all()

    def close(self) -> None:
        """Close the database driver."""
        for close in self._closers:
            close()

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        """Close the app when the `with` block ends."""
        self.close()


def build_app(
    settings: Settings,
    clock: Clock | None = None,
    *,
    pipeline: IngestionPipeline | None = None,
    extra_checks: Sequence[CheckFactory] = (),
    trace: QueryTrace | None = None,
) -> App:
    """Wire the app.

    ``pipeline`` swaps the ingestion steps; ``extra_checks`` appends release gates. ``trace`` records every Neo4j
    query the app runs (``ask --trace``).

    Settings are validated first (``ConfigError``). If wiring fails after the Neo4j driver was opened, the driver is
    closed before the error propagates, so a failed start never leaks a connection pool.
    """
    problems = settings.problems()
    if problems:
        raise ConfigError("invalid settings:\n  - " + "\n  - ".join(problems))
    ollama_http.configure(settings.ollama_timeout, settings.ollama_retries)
    telemetry.configure(settings.otel)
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
                    settings.neo4j_ca_file,
                )
            )
        used = driver
        if used is not None and settings.neo4j_read_only:
            used = cast("Driver", ReadOnlyDriver(used))
        if used is not None and trace is not None:
            used = cast("Driver", TracingDriver(used, trace))
        return _wire(settings, used, clock or SystemClock(), pipeline, extra_checks)
    except BaseException:  # close the Neo4j driver on any exit (even Ctrl-C) while wiring, then re-raise
        if driver is not None:
            driver.close()
        raise


class GraphStore(GraphWriter, EntityLookup, GuidanceQuery, GraphInspector, Resettable, Protocol):
    """The release-scoped graph store: written per release, read for answers, inspected by the gates."""


class RegistryStore(ReleaseRegistry, Resettable, Protocol):
    """The release registry; it can also be wiped in the demo database."""


class ChunkIndex(ChunkBackend, Resettable, Protocol):
    """The chunk search backend, wiped with the rest of the demo data."""


class EntityGraphStore(EntityStore, Resettable, Protocol):
    """The entity graph store of the document side."""


@dataclass(frozen=True)
class Stores:
    """Everything a backend provides. Services are built from these ports and never learn which backend made them."""

    graph: GraphStore
    graph_name: str
    registry: RegistryStore
    docs: DocStore
    entities: EntityGraphStore
    chunk_search: ChunkIndex
    communities: CommunityStore
    detector: CommunityDetector
    health: HealthProbe
    runner: CypherRunner | None
    closers: tuple[Callable[[], None], ...] = ()


class Backend(Protocol):
    """Port for the backend."""

    def stores(self, settings: Settings, clock: Clock) -> Stores:
        """Build the stores for this backend."""


class Neo4jBackend:
    """Every store is a Neo4j adapter over one shared driver."""

    def __init__(self, driver: Driver) -> None:
        """Create the Neo4j backend."""
        self._driver = driver

    def stores(self, settings: Settings, clock: Clock) -> Stores:
        """Build the stores for this backend."""
        db = settings.neo4j_database
        registry = Neo4jReleaseRegistry(self._driver, clock, db)
        return Stores(
            graph=Neo4jGraphStore(self._driver, db),
            graph_name="neo4j-graph",
            registry=registry,
            docs=Neo4jDocStore(self._driver, db),
            entities=Neo4jEntityStore(self._driver, db),
            chunk_search=Neo4jChunkSearcher(self._driver, db, quantization=settings.vector_quantization),
            communities=Neo4jCommunityStore(self._driver, db),
            detector=_detector(settings, self._driver),
            health=Neo4jHealthProbe(self._driver, registry, db),
            runner=Neo4jReadOnlyRunner(self._driver, db),
            closers=(self._driver.close,),
        )


class MemoryBackend:
    """Every store lives in this process; state lasts as long as the App."""

    def stores(self, settings: Settings, clock: Clock) -> Stores:  # noqa: ARG002 - no settings needed in memory
        """Build the stores for this backend."""
        registry = InMemoryReleaseRegistry(clock)
        docs = InMemoryDocStore()
        return Stores(
            graph=InMemoryGraphStore(),
            graph_name="memory-graph",
            registry=registry,
            docs=docs,
            entities=InMemoryEntityStore(),
            chunk_search=InMemoryChunkIndex(docs),
            communities=InMemoryCommunityStore(),
            detector=LouvainDetector(),
            health=InMemoryHealthProbe(registry),
            runner=None,
        )


def _detector(settings: Settings, driver: Driver) -> CommunityDetector:
    """Leiden in Neo4j Graph Data Science, or the plain-Python Louvain fallback when KG_COMMUNITIES=louvain."""
    if settings.communities == "louvain":
        return LouvainDetector()
    return Neo4jLeidenDetector(driver, settings.neo4j_database)


def _passage_store(settings: Settings, driver: Driver | None) -> PassageStore:
    """Choose the passage store named in the settings."""
    factory = PASSAGE_STORES.get(settings.passage_store)
    if factory is None:
        raise ValueError(f"unknown passage store '{settings.passage_store}'; known: {sorted(PASSAGE_STORES)}")
    return factory(settings, driver)


def _wire(
    settings: Settings,
    driver: Driver | None,
    clock: Clock,
    pipeline: IngestionPipeline | None,
    extra_checks: Sequence[CheckFactory],
) -> App:
    """Connect the stores, services and checks into one app."""
    backend: Backend = Neo4jBackend(driver) if driver is not None else MemoryBackend()
    st = backend.stores(settings, clock)
    passages = _passage_store(settings, driver)
    graph, registry = st.graph, st.registry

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
            manifests=ManifestFactory(clock, st.graph_name, settings.passage_store),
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
    return App(
        settings,
        pipeline,
        manager,
        registry,
        answerer,
        TemplateAnswerComposer(),
        (graph, passages, registry, st.chunk_search, st.entities, st.docs),
        st.health,
        _wire_docint(settings, st, clock),
        list(st.closers),
    )


def _wire_docint(settings: Settings, st: Stores, clock: Clock) -> DocIntServices:
    """Connect the document-intelligence services to the stores."""
    graph_services = build_graph_services(settings, st.docs, st.entities, st.communities, st.detector, clock=clock)
    kit = model_kit_for(settings)
    search_services = build_search_services(st.docs, st.chunk_search, kit)
    redactor = redactor_for(settings, kit.name_detectors)
    docint_pipeline = build_docint_pipeline(
        guard=read_guard_for(settings),
        ocr=ocr_for(settings),
        charts=chart_interpreters_for(settings),
        scanner=scanner_for(settings),
        redactor=redactor,
        contextualizer=contextualizer_for(settings),
    )
    sinks = build_ops_sinks(settings, clock)
    observer = CompositeObserver([AuditingObserver(sinks[0], redactor), GapObserver(sinks[1], clock, redactor)])
    lookup = StoredCommunities(st.communities)
    access = AccessGuard(st.docs, AclPolicy(), AuditingAccess(sinks[0]))

    def qa(watching: AnswerObserver | None) -> QaServices:
        return build_qa_services(
            settings,
            st.docs,
            graph_services,
            search_services,
            access=access,
            runner=st.runner,
            communities=lookup,
            observer=watching,
        )

    return DocIntServices(
        st.docs,
        docint_pipeline,
        graph_services,
        search_services,
        qa(observer),
        redactor,
        build_ops_services(
            clock,
            sinks,
            st.docs,
            graph_services,
            qa(None).answerer,
            pipeline=docint_pipeline,
            search=search_services,
            spend_cap=settings.spend_cap,
            resolves=group_resolver(settings),
        ),
        access,
    )
