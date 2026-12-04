"""The committed sample files are what the scripts write, and every one of them reads cleanly."""

from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image

import make_docint_samples
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.wiring.docint_ingest import build_docint_pipeline
from tests.unit.test_docint_pdf import FakeOcr

ROOT = Path(__file__).resolve().parents[2]

TYPES = ROOT / "data" / "docint" / "types"


def digest(path: Path) -> str:
    """The file's hash; for a PNG, the hash of its pixels, since zlib may pack the same pixels differently per CPU."""
    if path.suffix == ".png":
        with Image.open(path) as img:
            return hashlib.sha256(f"{img.mode} {img.size}".encode() + img.tobytes()).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_sample_files_are_reproducible(tmp_path: Path) -> None:
    make_docint_samples.main(tmp_path)
    committed = sorted(p.name for p in TYPES.iterdir())
    assert sorted(p.name for p in tmp_path.iterdir()) == committed
    assert {n: digest(tmp_path / n) for n in committed} == {n: digest(TYPES / n) for n in committed}


def test_every_sample_type_is_read_with_nothing_sent_to_review() -> None:
    build = build_docint_pipeline(ocr=FakeOcr()).build(entries_from_folder(TYPES))
    assert build.rejected == ()
    assert {d.doc_type for d in build.documents} == {
        "csv",
        "docx",
        "epub",
        "html",
        "json",
        "markdown",
        "odt",
        "pdf",
        "png",
        "pptx",
        "rtf",
        "text",
        "xlsx",
        "xml",
    }
    assert any(d.parent_id for d in build.documents)
    assert {"Table", "Figure", "Form"} <= {a.kind for a in build.artifacts}
