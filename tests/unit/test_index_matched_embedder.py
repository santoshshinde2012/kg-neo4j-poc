"""Questions use the model the chunks were indexed with; a reader who may see nothing never searches."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from kg_poc.api.app import ApiLimits, Corpus, create_api
from kg_poc.auth.membership import TokenMembership
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.verify import JwtVerifier
from kg_poc.config import ConfigError
from kg_poc.docint.access import Requester, Scope
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.indexing import ChunkIndexer
from kg_poc.docint.search.matching import IndexMatchedEmbedder, indexed_model
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.rerank import OverlapReranker
from kg_poc.docint.search.service import SearchService
from kg_poc.wiring.docint_models import ModelKit
from kg_poc.wiring.docint_search import build_search_services
from tests.contracts.docstore_contract import sample_build
from tests.tokens import AUDIENCE, ISSUER, FakeIssuer


class Wide:
    """A stand-in for the local model: another name and another number of dimensions."""

    name = "sentence-transformers:fake-384"
    dimensions = 384

    def embed(self, text: str) -> tuple[float, ...]:
        return tuple([1.0 / 384**0.5] * 384) if text else tuple([0.0] * 384)


class Untouchable:
    """A retriever that fails the test when it is asked anything."""

    name = "vector"

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:  # noqa: ARG002
        raise AssertionError("a reader who may see nothing must not reach an index")


def _indexed_offline() -> tuple[InMemoryDocStore, InMemoryChunkIndex]:
    docs = InMemoryDocStore()
    docs.write(sample_build())
    index = InMemoryChunkIndex(docs)
    ChunkIndexer(docs, index, HashingChunkEmbedder()).index_all()
    return docs, index


def test_nothing_indexed_or_a_matching_index_uses_the_configured_embedder() -> None:
    wide, hashing = Wide(), HashingChunkEmbedder()
    assert IndexMatchedEmbedder(wide, [hashing], lambda: "").chosen() is wide
    assert IndexMatchedEmbedder(wide, [hashing], lambda: wide.name).chosen() is wide


def test_an_index_built_offline_is_searched_with_the_offline_embedder(caplog: pytest.LogCaptureFixture) -> None:
    wide, hashing = Wide(), HashingChunkEmbedder()
    matched = IndexMatchedEmbedder(wide, [hashing], lambda: "hashing-256")
    with caplog.at_level(logging.WARNING):
        assert matched.name == "hashing-256"
        assert matched.dimensions == 256
        assert matched.embed("notice period") == hashing.embed("notice period")
    warnings = [r for r in caplog.records if "embedded with hashing-256" in r.getMessage()]
    assert len(warnings) == 1, "the switch is reported once, not on every question"
    assert "./run.sh docs index" in warnings[0].getMessage()


def test_an_unknown_index_model_keeps_the_configured_embedder() -> None:
    wide = Wide()
    assert IndexMatchedEmbedder(wide, [HashingChunkEmbedder()], lambda: "ollama:other").chosen() is wide


def test_indexed_model_reads_the_name_stored_on_the_chunks() -> None:
    empty = InMemoryDocStore()
    assert indexed_model(empty)() == ""
    docs, _ = _indexed_offline()
    assert indexed_model(docs)() == "hashing-256"


def test_local_models_answer_from_an_offline_index_without_an_error() -> None:
    docs, index = _indexed_offline()
    kit = ModelKit(Wide(), OverlapReranker(), (), local=True, fallbacks=(HashingChunkEmbedder(),))
    services = build_search_services(docs, index, kit)
    for mode in ("vector", "hybrid", "rerank"):
        hits = services.service.search("What is the notice period for the Globex contract?", mode=mode)
        assert hits, mode
    assert {"GLOBEX-ORION@1"} & {h.chunk.doc_id for h in services.service.search("notice period", mode="vector")}


def test_a_reader_who_may_see_nothing_never_reaches_an_index() -> None:
    docs, _ = _indexed_offline()
    service = SearchService(docs, {"vector": Untouchable()}, default="vector")
    nobody = Scope(
        Requester.of("leo", ["legal-only-elsewhere"]), frozenset(), frozenset(d.id for d in docs.documents())
    )
    assert service.search("anything", scope=nobody) == []


def test_a_setup_problem_is_a_503_with_the_command_to_run_not_a_500() -> None:
    idp = FakeIssuer()

    def broken(question: str, as_of: str | None, who: Requester) -> Any:  # noqa: ARG001
        raise ConfigError(
            "the vector index holds 256-number vectors but the embedding model gives 384. "
            "Run ./run.sh docs index to embed them again"
        )

    def broken_search(*_args: Any) -> Any:
        raise ConfigError("the vector index is missing. Run ./run.sh docs index")

    corpus = Corpus(ask=broken, search=broken_search)
    verifier = JwtVerifier(idp, issuer=ISSUER, audience=AUDIENCE)
    client = TestClient(create_api(corpus, verifier, TokenMembership(), PrincipalMap(), ApiLimits()))
    headers = {"Authorization": f"Bearer {idp.token(idp.claims('santosh', ('/procurement',)))}"}
    reply = client.post("/v1/ask", json={"question": "What does the vendor risk review cover?"}, headers=headers)
    assert reply.status_code == 503
    assert "./run.sh docs index" in reply.json()["detail"]
    searched = client.post("/v1/search", json={"query": "vendor risk"}, headers=headers)
    assert searched.status_code == 503  # the handler covers every route, not only /v1/ask
    assert "./run.sh docs index" in searched.json()["detail"]
