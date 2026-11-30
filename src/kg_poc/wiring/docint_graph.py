"""Wiring for the entity graph: extractor, resolution layers, communities and the services that use them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from kg_poc.adapters.docint.ollama_extractor import OllamaExtractor
from kg_poc.config import Settings
from kg_poc.docint.graph.cache import CachedExtractor, FileExtractionCache
from kg_poc.docint.graph.checker import OntologyChecker
from kg_poc.docint.graph.communities.detect import LouvainDetector
from kg_poc.docint.graph.communities.ports import CommunityStore
from kg_poc.docint.graph.communities.service import CommunityService
from kg_poc.docint.graph.communities.summarize import RuleSummarizer
from kg_poc.docint.graph.curation import MergeCuration
from kg_poc.docint.graph.extractors.gazetteer import load_gazetteer
from kg_poc.docint.graph.extractors.rules import RuleExtractor
from kg_poc.docint.graph.harvest import ChunkHarvester
from kg_poc.docint.graph.integrity import StoreIntegrity
from kg_poc.docint.graph.ontology import ONTOLOGY
from kg_poc.docint.graph.ports import (
    EntityResolver,
    Extractor,
    GraphIntegrity,
    GraphReader,
    GraphWriter,
    ReferenceLinker,
    ResolutionLayer,
)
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
from kg_poc.docint.ports import DocStore
from kg_poc.ports import (
    Clock,
)


class EntityStore(GraphWriter, GraphReader, Protocol):
    """An entity store: writes the graph, reads it back. Neo4j and in-memory stores both fit."""


@dataclass
class GraphServices:
    """The entity graph: the service that builds it and the ports it is read, written and checked through."""

    service: GraphService
    reader: GraphReader
    writer: GraphWriter
    integrity: GraphIntegrity
    communities: CommunityService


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


def build_graph_service(
    docs: DocStore,
    reader: GraphReader,
    writer: GraphWriter,
    *,
    extractor: Extractor,
    checker: OntologyChecker,
    resolver: EntityResolver,
    linker: ReferenceLinker,
) -> GraphService:
    """The graph service with its two helpers: the harvester that reads chunks and the curation of merges."""
    return GraphService(
        docs,
        reader,
        writer,
        extractor=extractor,
        harvester=ChunkHarvester(extractor, checker),
        resolver=resolver,
        linker=linker,
        curation=MergeCuration(reader, writer, resolver),
    )


def build_graph_services(
    settings: Settings,
    docs: DocStore,
    store: EntityStore,
    community_store: CommunityStore,
    clock: Clock,
) -> GraphServices:
    """Connect the entity graph and community services."""
    service = build_graph_service(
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
