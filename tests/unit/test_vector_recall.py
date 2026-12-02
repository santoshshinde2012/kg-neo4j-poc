"""Recall at k of the vector index against an exhaustive search, and the `docs vector-recall` command."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.model import Chunk
from kg_poc.docint.search.embedding import HashingChunkEmbedder
from kg_poc.docint.search.model import Hit, SearchFilter
from kg_poc.docint.search.recall import RecallReport, RecallRow, VectorRecall, render
from tests.contracts.docstore_contract import sample_build


def _hit(cid: str) -> Hit:
    return Hit(Chunk(cid, "D@1", "s", cid, "D > s", 1, None, 0), 1.0)


class Fixed:
    """An index and an exhaustive search that return fixed ids."""

    def __init__(self, approximate: list[str], exact: list[str]) -> None:
        self.approximate = approximate
        self.exact = exact

    def vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]:  # noqa: ARG002
        return [_hit(c) for c in self.approximate[:limit]]

    def text_hits(self, query: str, limit: int, flt: SearchFilter) -> list[Hit]:  # noqa: ARG002
        return []

    def exact_vector_hits(self, vector: tuple[float, ...], limit: int, flt: SearchFilter) -> list[Hit]:  # noqa: ARG002
        return [_hit(c) for c in self.exact[:limit]]

    def index_config(self) -> Mapping[str, str]:
        return {"quantization": "binary"}


def test_recall_is_the_share_of_the_exact_top_k_the_index_returned() -> None:
    fixed = Fixed(approximate=["a", "b", "x"], exact=["a", "b", "c"])
    report = VectorRecall(HashingChunkEmbedder(), fixed, fixed).measure(["q1", "q2"], k=3)
    assert [r.recall for r in report.rows] == pytest.approx([2 / 3, 2 / 3])
    assert report.mean == pytest.approx(2 / 3)
    assert report.lowest == pytest.approx(2 / 3)
    assert report.config == {"quantization": "binary"}
    text = render(report, floor=0.9)
    assert "vector index: quantization binary" in text
    assert "0.67  2/3  q1" in text
    assert text.endswith("BELOW THE FLOOR")


def test_nothing_to_find_counts_as_full_recall_and_k_must_be_positive() -> None:
    assert RecallRow("q", 0, 0).recall == 1.0
    empty = RecallReport(5, {}, ())
    assert (empty.mean, empty.lowest) == (1.0, 1.0)
    fixed = Fixed([], [])
    with pytest.raises(ValueError, match="at least 1"):
        VectorRecall(HashingChunkEmbedder(), fixed, fixed).measure(["q"], k=0)


@pytest.fixture
def app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    return app


def test_the_command_reports_full_recall_for_the_exact_in_memory_index(
    app: App, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(_parser().parse_args(["docs", "vector-recall", "--k", "3"]), app) == 0
    out = capsys.readouterr().out
    assert "vector index: index in memory (exact)" in out
    assert "recall at 3 against an exhaustive search" in out
    assert out.strip().endswith("floor 0.90: ok")


def test_the_command_exits_1_below_the_floor(app: App, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(_parser().parse_args(["docs", "vector-recall", "--min", "1.01"]), app) == 1
    assert "BELOW THE FLOOR" in capsys.readouterr().out


def test_the_quantization_setting_is_checked() -> None:
    assert Settings.from_env({"KG_VECTOR_QUANTIZATION": "SCALAR"}).vector_quantization == "scalar"
    assert Settings.from_env({}).vector_quantization == "binary"
    with pytest.raises(ConfigError, match="KG_VECTOR_QUANTIZATION is 'int4'"):
        Settings.from_env({"KG_VECTOR_QUANTIZATION": "int4"})
