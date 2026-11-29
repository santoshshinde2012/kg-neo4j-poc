"""Run the shared adapter contracts against every non-Neo4j implementation."""

from __future__ import annotations

from pathlib import Path

import pytest

from kg_poc.adapters.clock import FixedClock
from kg_poc.adapters.memory_graph import InMemoryGraphStore
from kg_poc.adapters.memory_release import InMemoryReleaseRegistry
from kg_poc.retrieval.memory_store import FilePassageStore, InMemoryPassageStore
from kg_poc.retrieval.scoring import EmbeddingScorer, HashingEmbedder, KeywordScorer
from tests.contracts.graph_contract import check_graph_contract
from tests.contracts.passage_contract import PassagesUnderTest, check_passage_contract
from tests.contracts.registry_contract import check_registry_contract


def test_in_memory_graph_store_meets_the_graph_contract() -> None:
    check_graph_contract(InMemoryGraphStore())


@pytest.mark.parametrize("kind", ["memory-keyword", "memory-vector", "file-keyword", "file-vector"])
def test_passage_stores_meet_the_passage_contract(kind: str, tmp_path: Path) -> None:
    scorer = KeywordScorer() if kind.endswith("keyword") else EmbeddingScorer(HashingEmbedder())
    store: PassagesUnderTest = (
        InMemoryPassageStore(scorer) if kind.startswith("memory") else FilePassageStore(tmp_path / "p", scorer)
    )
    check_passage_contract(store)


def test_in_memory_registry_meets_the_registry_contract() -> None:
    check_registry_contract(InMemoryReleaseRegistry(FixedClock()))


def test_in_memory_doc_store_meets_the_corpus_contract() -> None:
    from kg_poc.docint.memory_store import InMemoryDocStore
    from tests.contracts.docstore_contract import check_docstore_contract

    check_docstore_contract(InMemoryDocStore())


def test_in_memory_entity_store_meets_the_entity_contract() -> None:
    from kg_poc.docint.graph.memory_store import InMemoryEntityStore
    from kg_poc.docint.memory_store import InMemoryDocStore
    from tests.contracts.entity_store_contract import check_entity_store_contract

    check_entity_store_contract(InMemoryEntityStore(), InMemoryDocStore())


def test_in_memory_chunk_index_meets_the_chunk_search_contract() -> None:
    from kg_poc.docint.memory_store import InMemoryDocStore
    from kg_poc.docint.search.memory_index import InMemoryChunkIndex
    from tests.contracts.chunk_search_contract import check_chunk_search_contract

    docs = InMemoryDocStore()
    check_chunk_search_contract(InMemoryChunkIndex(docs), docs)
