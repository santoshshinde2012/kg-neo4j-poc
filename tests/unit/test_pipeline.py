from __future__ import annotations

from pathlib import Path

import pytest

from kg_poc.composition import build_pipeline
from kg_poc.ingest.catalog import CatalogError, load_catalog, load_vocabulary
from tests.helpers import V1, V2


def test_v1_build_publishes_valid_rows_and_reports_everything_else() -> None:
    result = build_pipeline().build(V1)
    report = result.report
    assert report.documents_read == ("MAN-600@2", "MAN-450@1", "MAN-300@1")
    assert report.readers_used == {
        "MAN-600@2": "markdown-text",
        "MAN-450@1": "pdf-text-layer",
        "MAN-300@1": "markdown-text",
    }
    assert [u.doc_version_id for u in report.unsupported] == ["MAN-700@1"]
    assert len(result.batch.instructions) == 7
    reasons = sorted(r for h in report.held_for_review for r in h.reasons)
    assert len(reasons) == 3
    assert any("°F" in r for r in reasons)
    assert any("F2" in r for r in reasons)
    assert any("Dehydrate" in r for r in reasons)
    assert any("AirFryer 300" in w for w in report.warnings), "catalog and manual disagreement is reported"
    assert result.expected_documents == ("MAN-600@2", "MAN-450@1", "MAN-300@1", "MAN-700@1")


def test_cross_page_pdf_row_keeps_the_footnote_from_the_next_page() -> None:
    result = build_pipeline().build(V1)
    tray = next(u for u in result.batch.instructions if u.accessory == "Baking tray")
    assert tray.evidence.page == 1
    assert [(q.marker, q.text) for q in tray.qualifiers] == [("F1", "Preheat the oven for 5 minutes first.")]
    continued = next(u for u in result.batch.instructions if u.food_id == "FOOD-TOAST")
    assert (continued.evidence.page, continued.evidence.row, continued.evidence.section) == (
        2,
        3,
        "1. Cooking guide",
    )


def test_build_is_deterministic_and_v2_changes_only_the_revised_manual() -> None:
    a, b = build_pipeline().build(V1), build_pipeline().build(V1)
    assert a.batch == b.batch
    assert a.passages == b.passages
    v2 = build_pipeline().build(V2)
    changed = {u.evidence.doc_version_id for u in v2.batch.instructions} - {
        u.evidence.doc_version_id for u in a.batch.instructions
    }
    assert changed == {"MAN-600@3"}
    temperature = next(
        u
        for u in v2.batch.instructions
        if u.appliance_id == "HO-600" and u.food_id == "FOOD-CHICKEN-WINGS" and u.mode_id == "MODE-CONVECTION"
    )
    assert temperature.temperature_text == "190"


def test_catalog_and_vocabulary_errors_are_explicit(tmp_path: Path) -> None:
    bad = tmp_path / "catalog.csv"
    bad.write_text("appliance_id,appliance_name\nAP-1,x\n", encoding="utf-8")
    with pytest.raises(CatalogError, match="missing columns"):
        load_catalog(bad)
    vocab = tmp_path / "v.json"
    vocab.write_text('{"foods": [{"id": "A", "name": "a"}, {"id": "A", "name": "b"}]}', encoding="utf-8")
    with pytest.raises(CatalogError, match="duplicate"):
        load_vocabulary(vocab)


def test_manual_link_cannot_escape_the_dataset(tmp_path: Path) -> None:
    (tmp_path / "catalog.csv").write_text(
        "appliance_id,appliance_name,category,region,feature_ids,manual_id,manual_version,manual_file,"
        "supersedes_version\nAP-1,x,Oven,EU,,M,1,../../etc/hosts,\n",
        encoding="utf-8",
    )
    (tmp_path / "vocabulary.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="escapes"):
        build_pipeline().build(tmp_path)
