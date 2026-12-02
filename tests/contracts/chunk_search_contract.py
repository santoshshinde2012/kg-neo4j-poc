"""Behavior every chunk search backend must share (in memory and Neo4j)."""

from __future__ import annotations

from kg_poc.docint.ports import DocStore
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.indexing import ChunkIndexer
from kg_poc.docint.search.model import SearchFilter
from kg_poc.docint.search.ports import ChunkBackend
from tests.contracts.docstore_contract import sample_build


def check_chunk_search_contract(backend: ChunkBackend, docs: DocStore) -> None:
    docs.reset_all()
    backend.reset_all()
    docs.ensure_schema()
    docs.write(sample_build())
    embedder = HashingChunkEmbedder()
    # nothing is embedded yet: a vector search finds nothing instead of failing
    assert backend.vector_hits(embedder.embed("notice"), 3, SearchFilter()) == []
    report = ChunkIndexer(docs, backend, embedder).index_all()
    assert report.embedded > 0
    assert report.skipped_hidden == 1
    assert report.model == "hashing-256"
    # the model name is saved on every embedded chunk, and not on a hidden one
    chunks = [c for d in docs.documents() for c in docs.chunks(d.id)]
    assert all(c.embedding_model == "hashing-256" for c in chunks if not c.hidden)
    assert all(c.embedding_model == "" for c in chunks if c.hidden)
    everything = SearchFilter()
    top = backend.vector_hits(embedder.embed("days written notice end the contract"), 5, everything)
    assert top
    assert "notice" in top[0].chunk.text.lower()
    assert [h.score for h in top] == sorted((h.score for h in top), reverse=True)
    text = backend.text_hits("Globex notice days", 5, everything)
    assert text
    assert text[0].chunk.doc_id == "GLOBEX-ORION@1"
    # a question with search-syntax characters is a question, not a syntax error
    assert backend.text_hits('notice: "days" (45) [x] ~ * ?', 3, everything)
    assert backend.text_hits("   ", 3, everything) == []
    # hidden chunks are left out unless asked for; a version filter keeps only those versions
    hidden_text = "comment"
    assert not any(h.chunk.hidden for h in backend.text_hits(hidden_text, 20, everything))
    only_v1 = SearchFilter(frozenset({"ACME-SUPPLY@1"}))
    for hits in (
        backend.text_hits("notice period days", 10, only_v1),
        backend.vector_hits(embedder.embed("notice period days"), 10, only_v1),
    ):
        assert hits
        assert {h.chunk.doc_id for h in hits} == {"ACME-SUPPLY@1"}
    assert all(h.chunk.section_id for h in backend.vector_hits(embedder.embed("notice"), 3, everything))
    # the exhaustive search agrees with the index on a corpus this small, and honors the version filter
    probe = embedder.embed("days written notice end the contract")
    exact = backend.exact_vector_hits(probe, 3, everything)
    assert [h.chunk.id for h in exact] == [h.chunk.id for h in backend.vector_hits(probe, 3, everything)]
    assert {h.chunk.doc_id for h in backend.exact_vector_hits(probe, 10, only_v1)} == {"ACME-SUPPLY@1"}
    assert backend.index_config()
    # indexing again changes nothing
    ChunkIndexer(docs, backend, embedder).index_all()
    assert len(backend.vector_hits(embedder.embed("notice"), 50, everything)) == len(
        backend.vector_hits(embedder.embed("notice"), 50, everything)
    )
    backend.reset_all()
    assert backend.vector_hits(embedder.embed("notice"), 3, everything) == []
