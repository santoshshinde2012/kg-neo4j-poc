"""OCR quality: text chunks keep the OCR confidence of their blocks, a page report flags weak pages, answers warn."""

from __future__ import annotations

from pathlib import Path

import pytest

import docint_pdf_builders as samples
from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.chunking import build_parts
from kg_poc.docint.corpus import CorpusEntry
from kg_poc.docint.model import Block, BlockKind, DocumentRecord
from kg_poc.docint.ops import ocr_quality
from kg_poc.docint.ops.ocr_quality import PageQuality
from kg_poc.wiring.docint_ingest import build_docint_pipeline
from tests.helpers import ANALYST
from tests.unit.test_docint_pdf import FakeOcr, scan_lines

DOC = DocumentRecord("D@1", "D", "Doc", "d.pdf", "pdf", "1", "sha", "pdf")


def _para(text: str, quality: float | None, page: int = 1) -> Block:
    return Block(BlockKind.PARAGRAPH, text, page, quality=quality)


def test_a_text_chunk_keeps_the_ocr_confidence_of_its_blocks() -> None:
    mixed = build_parts(DOC, [_para("one two three four", 0.5), _para("five six seven eight", None)])
    assert mixed.chunks[0].quality == 0.75  # typed text counts as certain, weighted by words
    typed = build_parts(DOC, [_para("typed text only", None)])
    assert typed.chunks[0].quality is None
    long = build_parts(DOC, [_para("A first sentence here. " * 40, 0.42)], max_chars=200)
    assert len(long.chunks) > 1
    assert {c.quality for c in long.chunks} == {0.42}  # a split paragraph keeps its confidence


@pytest.fixture
def weak_scan(tmp_path: Path) -> App:
    pdf = samples.build_mixed_pdf(tmp_path / "mixed.pdf", tmp_path)
    build = build_docint_pipeline(ocr=FakeOcr(scan_lines(0.4))).build(
        [CorpusEntry(pdf, "MIXED", "Mixed scans", acl=("group:procurement",))]
    )
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(build)
    app.docint.search.indexer.index_all()
    return app


def test_the_page_report_flags_the_weak_scan(weak_scan: App) -> None:
    pages = ocr_quality.measure(weak_scan.docint.store)
    scan = next(p for p in pages if p.page == 3)
    assert scan.doc_id == "MIXED@1"
    assert scan.score == 0.4
    assert scan.words > 10
    assert ocr_quality.below(pages, ocr_quality.DEFAULT_FLOOR) == [p for p in pages if p.score < 0.6]
    text = ocr_quality.render(pages, ocr_quality.DEFAULT_FLOOR)
    assert "p.3" in text
    assert "review: check against the page image" in text
    assert ocr_quality.render([], 0.6) == "No stored text was read by OCR."


def test_render_counts_pages_below_the_floor() -> None:
    pages = [PageQuality("A@1", 1, 0.95, 40, 1), PageQuality("A@1", 2, 0.55, 30, 2)]
    text = ocr_quality.render(pages, 0.6)
    assert text.endswith("2 page(s), 1 below 0.60")
    assert text.count("review:") == 1


def test_the_cli_reports_and_can_fail(weak_scan: App, capsys: pytest.CaptureFixture[str]) -> None:
    def run(*words: str) -> tuple[int, str]:
        capsys.readouterr()
        code = _run(_parser().parse_args(["docs", "ocr-quality", *words]), weak_scan)
        return code, capsys.readouterr().out

    code, out = run()
    assert code == 0
    assert "0.40" in out
    assert run("--strict")[0] == 1
    assert run("--strict", "--below", "0.3")[0] == 0


def test_an_answer_from_a_weak_scan_says_so(weak_scan: App) -> None:
    answer = weak_scan.docint.qa.answerer.ask(
        "How many days before expiry must renewal notice be given?", requester=ANALYST
    )
    assert "90 days" in answer.text
    assert any("was read from a picture; check the page image" in w for w in answer.warnings)
