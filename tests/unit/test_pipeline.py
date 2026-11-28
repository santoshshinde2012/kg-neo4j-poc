from __future__ import annotations

from pathlib import Path

import pytest

from kg_poc.composition import build_pipeline
from kg_poc.ingest.catalog import CatalogError, load_catalog, load_vocabulary
from tests.helpers import V1, V2


def test_v1_build_publishes_valid_rows_and_reports_everything_else() -> None:
    result = build_pipeline().build(V1)
    report = result.report
    assert report.documents_read == ("LBL-A@2", "LBL-D@1", "LBL-K@1")
    assert report.readers_used == {"LBL-A@2": "markdown-text", "LBL-D@1": "pdf-text-layer", "LBL-K@1": "markdown-text"}
    assert [u.doc_version_id for u in report.unsupported] == ["LBL-M@1"]
    assert len(result.batch.instructions) == 7
    reasons = sorted(r for h in report.held_for_review for r in h.reasons)
    assert len(reasons) == 3
    assert any("lb/ac" in r for r in reasons)
    assert any("F2" in r for r in reasons)
    assert any("Pest Q" in r for r in reasons)
    assert any("Product K 5EC" in w for w in report.warnings), "catalog and label disagreement is reported"
    assert result.expected_documents == ("LBL-A@2", "LBL-D@1", "LBL-K@1", "LBL-M@1")


def test_cross_page_pdf_row_keeps_the_footnote_from_the_next_page() -> None:
    result = build_pipeline().build(V1)
    drench = next(u for u in result.batch.instructions if u.method == "Soil drench")
    assert drench.evidence.page == 1
    assert [(q.marker, q.text) for q in drench.qualifiers] == [("F1", "Apply once per season only (placeholder).")]
    continued = next(u for u in result.batch.instructions if u.crop_id == "CROP-G")
    assert (continued.evidence.page, continued.evidence.row, continued.evidence.section) == (
        2,
        3,
        "1. Directions for use",
    )


def test_build_is_deterministic_and_v2_changes_only_the_revised_label() -> None:
    a, b = build_pipeline().build(V1), build_pipeline().build(V1)
    assert a.batch == b.batch
    assert a.passages == b.passages
    v2 = build_pipeline().build(V2)
    changed = {u.evidence.doc_version_id for u in v2.batch.instructions} - {
        u.evidence.doc_version_id for u in a.batch.instructions
    }
    assert changed == {"LBL-A@3"}
    rate = next(
        u for u in v2.batch.instructions if u.product_id == "P-A" and u.crop_id == "CROP-B" and u.pest_id == "PEST-C"
    )
    assert rate.rate_text == "0.6"


def test_catalog_and_vocabulary_errors_are_explicit(tmp_path: Path) -> None:
    bad = tmp_path / "catalog.csv"
    bad.write_text("product_id,product_name\nP-1,x\n", encoding="utf-8")
    with pytest.raises(CatalogError, match="missing columns"):
        load_catalog(bad)
    vocab = tmp_path / "v.json"
    vocab.write_text('{"crops": [{"id": "A", "name": "a"}, {"id": "A", "name": "b"}]}', encoding="utf-8")
    with pytest.raises(CatalogError, match="duplicate"):
        load_vocabulary(vocab)


def test_label_link_cannot_escape_the_dataset(tmp_path: Path) -> None:
    (tmp_path / "catalog.csv").write_text(
        "product_id,product_name,formulation,market,ingredient_ids,label_doc_id,label_version,label_file,"
        "supersedes_version\nP-1,x,SC,M1,,L,1,../../etc/hosts,\n",
        encoding="utf-8",
    )
    (tmp_path / "vocabulary.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="escapes"):
        build_pipeline().build(tmp_path)
