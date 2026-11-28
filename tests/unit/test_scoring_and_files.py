from __future__ import annotations

import math
from pathlib import Path

import pytest

from kg_poc.adapters.neo4j_passages import lucene_query
from kg_poc.retrieval.memory_store import FilePassageStore, passage_from_json, passage_to_json
from kg_poc.retrieval.scoring import HashingEmbedder, KeywordScorer, tokens
from tests.helpers import row_passage


def test_tokens_drop_stopwords_and_keep_decimals() -> None:
    assert tokens("What does the label say about 0.5 L/ha?") == ["0.5", "l", "ha"]


def test_hashing_embedder_is_deterministic_and_normalized() -> None:
    e = HashingEmbedder(64)
    v = e.embed("Crop B Pest C foliar spray")
    assert v == HashingEmbedder(64).embed("Crop B Pest C foliar spray")
    assert math.isclose(sum(x * x for x in v), 1.0)
    assert e.dimensions == 64 == len(v)
    assert e.embed("") == tuple([0.0] * 64)


def test_keyword_scorer_ranks_the_matching_passage_first() -> None:
    hits = KeywordScorer().score("gloves", [row_passage(), row_passage(text="Wear gloves.", pid="x")])
    assert [h.passage.passage_id for h in hits] == ["x"]


def test_lucene_query_cannot_carry_query_syntax() -> None:
    q = lucene_query('Crop B" OR text:* AND (x) ~2 \\ ^3')
    assert q == '"2" OR "3" OR "b" OR "crop" OR "text" OR "x"'
    assert lucene_query("the of") == ""


def test_file_store_round_trip_and_safe_release_ids(tmp_path: Path) -> None:
    p = row_passage()
    assert passage_from_json(passage_to_json(p)) == p
    store = FilePassageStore(tmp_path, KeywordScorer())
    store.write("R0001", [p])
    assert (tmp_path / "R0001.json").is_file()
    assert not list(tmp_path.glob("*.tmp")), "writes are atomic (temp file then rename)"
    with pytest.raises(ValueError, match="unsafe"):
        store.has_release("../x")
