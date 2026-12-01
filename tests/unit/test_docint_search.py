"""Search: embedders, rank fusion, re-rank, filters, the index run, the measurement and the commands."""

from __future__ import annotations

import pytest

from kg_poc.adapters.docint.ollama_embedder import OllamaChunkEmbedder
from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.model import Chunk
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.evaluation import Question, compare_context, load_questions, measure
from kg_poc.docint.search.evaluation import render as render_eval
from kg_poc.docint.search.memory_index import InMemoryChunkIndex
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.ports import Retriever
from kg_poc.docint.search.rerank import OverlapReranker
from kg_poc.docint.search.retrievers import FusedRetriever, RerankedRetriever
from kg_poc.docint.search.service import SearchService
from kg_poc.wiring.docint_models import offline_kit
from kg_poc.wiring.docint_search import retrievers_for
from tests.contracts.docstore_contract import CORPUS, sample_build


def _chunk(cid: str, text: str, where: str = "Doc > Section", hidden: bool = False) -> Chunk:
    return Chunk(cid, cid.split(":", maxsplit=1)[0], "s", text, where, 1, None, 1, hidden=hidden)


class Fixed:
    def __init__(self, name: str, ids: list[str]) -> None:
        self.name = name
        self._ids = ids

    def search(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:  # noqa: ARG002
        return [Hit(_chunk(i, i), 1.0) for i in self._ids][:limit]


def test_the_hashing_embedder_is_stable_normalized_and_matches_shared_words() -> None:
    e = HashingChunkEmbedder()
    a = e.embed("days written notice")
    assert a == e.embed("days written notice")
    assert len(a) == e.dimensions == 256
    assert abs(sum(v * v for v in a) - 1.0) < 1e-9
    assert e.name == "hashing-256"
    same = sum(x * y for x, y in zip(a, e.embed("notice in days"), strict=True))
    other = sum(x * y for x, y in zip(a, e.embed("unit price of the widget"), strict=True))
    assert same > other
    assert e.embed("") == tuple([0.0] * 256)


def test_the_ollama_embedder_learns_its_size_and_rejects_an_empty_answer() -> None:
    calls: list[dict[str, object]] = []

    def post(url: str, body: dict[str, object]) -> dict[str, object]:  # noqa: ARG001
        calls.append(body)
        return {"embedding": [3.0, 4.0]}

    model = OllamaChunkEmbedder("http://x/", "nomic", post=post)
    assert model.name == "ollama:nomic"
    assert model.dimensions == 2
    assert model.embed("hi") == (0.6, 0.8)
    with pytest.raises(ValueError, match="returned no vector"):
        OllamaChunkEmbedder("http://x", "m", post=lambda _u, _b: {}).embed("x")


def test_reciprocal_rank_fusion_rewards_agreement_and_explains_where_a_hit_came_from() -> None:
    fused = FusedRetriever([Fixed("vector", ["a", "b", "c"]), Fixed("keyword", ["c", "b", "d"])], k=60)
    hits = fused.search("q", 4, SearchFilter())
    assert [h.chunk.id for h in hits] == ["c", "b", "a", "d"]
    assert hits[0].score == pytest.approx(1 / 63 + 1 / 61, abs=1e-6)
    assert dict(hits[1].sources) == {"vector": 2, "keyword": 2}
    assert len(fused.search("q", 2, SearchFilter())) == 2


def test_the_reranker_prefers_the_chunk_that_holds_the_question_and_names_the_document() -> None:
    plain = Hit(
        _chunk("A:c1", "Either party may end this contract with 45 days written notice.", "Other > Notice"), 1.0
    )
    named = Hit(
        _chunk("B:c1", "Either party may end this contract with 30 days written notice.", "Globex > Notice"), 0.9
    )
    out = OverlapReranker().rerank("Globex notice days", [plain, named])
    assert [h.chunk.id for h in out] == ["B:c1", "A:c1"]
    assert OverlapReranker().rerank("the of", [plain]) == [plain]  # only stop words: unchanged
    ranked = RerankedRetriever(Fixed("x", ["A:c1", "B:c1"]), OverlapReranker(), pool=5, name="r")
    assert ranked.name == "r"
    assert len(ranked.search("notice", 1, SearchFilter())) == 1


def test_a_filter_hides_comments_and_other_versions() -> None:
    visible, hidden = _chunk("D@1:c1", "x"), _chunk("D@1:c2", "y", hidden=True)
    assert SearchFilter().allows(visible)
    assert not SearchFilter().allows(hidden)
    assert SearchFilter(include_hidden=True).allows(hidden)
    assert not SearchFilter(frozenset({"D@2"})).allows(visible)


@pytest.fixture
def search_app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    return app


def test_every_mode_finds_the_right_chunk_and_a_date_picks_the_version(search_app: App) -> None:
    svc = search_app.docint.search.service
    assert svc.modes == ["keyword", "vector", "hybrid", "rerank"]
    for mode in svc.modes:
        top = svc.search("How many days notice does the Globex contract need?", mode=mode, limit=3)
        assert "GLOBEX-ORION@1" in {h.chunk.doc_id for h in top}
    march = svc.search("notice period days", as_of="2026-03-15", limit=10)
    august = svc.search("notice period days", as_of="2026-08-01", limit=10)
    assert "ACME-SUPPLY@1" in {h.chunk.doc_id for h in march}
    assert "ACME-SUPPLY@2" not in {h.chunk.doc_id for h in march}
    assert "ACME-SUPPLY@2" in {h.chunk.doc_id for h in august}
    with pytest.raises(ValueError, match="unknown search mode"):
        svc.search("x", mode="magic")
    with pytest.raises(ValueError, match="needs a question"):
        svc.search("  ")


def test_indexing_saves_the_model_name_per_chunk_and_leaves_hidden_chunks_out(search_app: App) -> None:
    store = search_app.docint.store
    chunks = [c for d in store.documents() for c in store.chunks(d.id)]
    assert {c.embedding_model for c in chunks if not c.hidden} == {"hashing-256"}
    assert {c.embedding_model for c in chunks if c.hidden} == {""}


def test_the_where_am_i_line_raises_recall_in_every_mode(search_app: App) -> None:
    s = search_app.docint.search
    questions, k = load_questions(CORPUS.parent / "gold" / "search.json")
    rows = {r.strategy: r for r in compare_context(s.variants, s.docs, questions, k)}
    for mode in ("keyword", "vector", "hybrid", "rerank"):
        assert rows[f"{mode} (with context)"].recall >= rows[f"{mode} (no context)"].recall
    assert rows["keyword (with context)"].recall > rows["keyword (no context)"].recall
    assert rows["rerank (with context)"].recall >= 0.9
    assert "recall" in render_eval(list(rows.values()), len(questions), k)


def test_measure_reports_the_questions_it_missed() -> None:
    docs = InMemoryDocStore()
    docs.write(sample_build())
    nothing: dict[str, Retriever] = {"none": Fixed("none", [])}
    row = measure(nothing, docs, [Question("anything", (("X", "y"),), "2026-03-15")])[0]
    assert (row.recall, row.mrr, row.missed) == (0.0, 0.0, ("anything",))


def test_the_embedder_choice_follows_the_setting() -> None:
    assert isinstance(offline_kit(Settings()).embedder, HashingChunkEmbedder)
    assert offline_kit(Settings(embed_model="nomic")).embedder.name == "ollama:nomic"
    assert isinstance(offline_kit(Settings()).reranker, OverlapReranker)
    retrievers = retrievers_for(search_backend(), HashingChunkEmbedder(), OverlapReranker())
    assert list(retrievers) == ["keyword", "vector", "hybrid", "rerank"]


def search_backend() -> InMemoryChunkIndex:
    return InMemoryChunkIndex(InMemoryDocStore())


def test_the_search_commands(search_app: App, capsys: pytest.CaptureFixture[str]) -> None:
    def run(*words: str) -> str:
        capsys.readouterr()
        assert _run(_parser().parse_args(["docs", *words]), search_app) == 0
        return capsys.readouterr().out

    assert "embedded 29 chunks with hashing-256 (256 dimensions); 1 hidden chunks left out" in run("index")
    out = run("search", "Globex notice days", "--mode", "hybrid", "--limit", "2")
    assert "GLOBEX-ORION@1" in out
    assert "found by:" in out
    assert "ACME-SUPPLY@2" in run("search", "notice period", "--as-of", "2026-08-01")
    assert "rerank (with context)" in run("search-eval")
    with pytest.raises(SystemExit):
        _parser().parse_args(["docs", "search", "x", "--mode", "magic"])


def test_a_service_can_be_built_from_any_retrievers() -> None:
    docs = InMemoryDocStore()
    svc = SearchService(docs, {"only": Fixed("only", ["A:c1"])}, default="only")
    assert [h.chunk.id for h in svc.search("anything")] == ["A:c1"]
