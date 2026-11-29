"""The stage gaps: equations, legacy Office files through converters, and re-ingest of what changed."""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest

from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import CorpusEntry, entries_from_folder
from kg_poc.docint.model import BlockKind
from kg_poc.docint.ports import BlockReader
from kg_poc.docint.readers.docx import DocxReader
from kg_poc.docint.readers.html import parse_html
from kg_poc.docint.readers.legacy import (
    ConvertedReader,
    LibreOfficeConverter,
    TextutilConverter,
    legacy_readers,
)
from kg_poc.docint.readers.pptx import PptxReader
from kg_poc.docint.registry import UnsupportedFormatError
from kg_poc.wiring.docint_ingest import build_docint_pipeline
from tests.contracts.docstore_contract import CORPUS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import docint_builders as build  # noqa: E402


def test_mathml_in_a_page_becomes_an_equation_block_with_the_tex_when_given() -> None:
    blocks = parse_html(
        "<p>The score:</p><math><mi>s</mi><mo>=</mo><mn>2</mn></math>"
        "<p>Again:</p><math><semantics><mi>x</mi>"
        '<annotation encoding="application/x-tex">x^2</annotation></semantics></math>'
    )
    equations = [b.text for b in blocks if b.kind is BlockKind.EQUATION]
    assert equations == ["s = 2", "x^2"]
    assert [b.text for b in blocks if b.kind is BlockKind.PARAGRAPH] == ["The score:", "Again:"]


def test_an_equation_on_a_slide_is_kept_as_an_equation(tmp_path: Path) -> None:
    source = build.build_pptx(tmp_path / "a.pptx")
    patched = tmp_path / "b.pptx"
    math = (
        '<p:sp><p:nvSpPr><p:cNvPr id="9" name="Eq"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/><p:txBody>'
        '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:r><m:t>E=mc2</m:t></m:r>'
        "</m:oMath></p:txBody></p:sp>"
    )
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(patched, "w") as out:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "ppt/slides/slide1.xml":
                data = data.replace(b"</p:spTree>", math.encode() + b"</p:spTree>")
            out.writestr(item, data)
    blocks = PptxReader().read(patched).blocks
    assert [b.text for b in blocks if b.kind is BlockKind.EQUATION] == ["E=mc2"]


class FakeConverter:
    def __init__(self, name: str, handles: set[str], *, works: bool = True, there: bool = True) -> None:
        self.name = name
        self.handles = frozenset(handles)
        self._works = works
        self._there = there
        self.calls: list[tuple[str, str]] = []

    def available(self) -> bool:
        return self._there

    def convert(self, source: Path, folder: Path, target: str) -> Path | None:
        self.calls.append((source.name, target))
        if not self._works:
            return None
        out = folder / f"{source.stem}.{target}"
        shutil.copy(build.build_docx(folder / "seed.docx"), out)
        return out


def test_a_legacy_file_is_converted_and_read_with_a_note_about_it(tmp_path: Path) -> None:
    converter = FakeConverter("fake", {"doc"})
    reader = ConvertedReader("doc", DocxReader(), [converter])
    old = tmp_path / "old.doc"
    old.write_bytes(b"\xd0\xcf\x11\xe0 legacy")
    result = reader.read(old)
    assert result.blocks
    assert any("converted from .doc with fake" in w for w in result.warnings)
    assert converter.calls == [("old.doc", "docx")]
    assert reader.file_types == frozenset({"doc"})
    broken = ConvertedReader("doc", DocxReader(), [FakeConverter("bad", {"doc"}, works=False)]).read(old)
    assert broken.blocks == ()
    assert "could not be converted" in broken.warnings[0]
    second = FakeConverter("second", {"doc"})
    chain = ConvertedReader("doc", DocxReader(), [FakeConverter("bad", {"doc"}, works=False), second]).read(old)
    assert chain.blocks
    assert second.calls


def test_a_legacy_type_is_registered_only_when_a_converter_for_it_is_installed() -> None:
    modern: list[BlockReader] = [DocxReader(), PptxReader()]
    assert legacy_readers(modern, []) == []
    missing = FakeConverter("none", {"doc", "ppt"}, there=False)
    assert legacy_readers(modern, [missing]) == []
    only_doc = legacy_readers(modern, [FakeConverter("w", {"doc"})])
    assert [r.name for r in only_doc] == ["doc-via-docx"]
    both = legacy_readers(modern, [FakeConverter("lo", {"doc", "xls", "ppt"})])
    assert sorted(t for r in both for t in r.file_types) == ["doc", "ppt"]  # no xlsx reader was given
    bare = build_docint_pipeline(converters=[])
    with pytest.raises(UnsupportedFormatError, match="no converter is registered"):
        bare._readers.reader_for("doc")
    assert build_docint_pipeline(converters=[FakeConverter("w", {"doc"})])._readers.reader_for("doc")


def test_converters_call_their_program_with_a_fixed_argument_list(tmp_path: Path) -> None:
    seen: list[Sequence[str]] = []

    wrote = {"yes": True}

    def run(argv: Sequence[str]) -> int:
        seen.append(argv)
        if wrote["yes"]:
            target = Path(argv[argv.index("-output") + 1]) if "-output" in argv else Path(argv[-2]) / "a.docx"
            target.write_bytes(b"x")
        return 0

    src = tmp_path / "a.doc"
    src.write_bytes(b"x")
    out = tmp_path / "out"
    out.mkdir()
    wrote["yes"] = False
    assert TextutilConverter(run=run).convert(src, out, "docx") is None  # the program ran but wrote no result file
    wrote["yes"] = True
    assert TextutilConverter(run=run).convert(src, out, "docx") == out / "a.docx"
    assert seen[-1][:3] == ["textutil", "-convert", "docx"]
    assert LibreOfficeConverter(run=run).convert(src, out, "docx") == out / "a.docx"
    assert seen[-1][:4] == ["soffice", "--headless", "--convert-to", "docx"]

    def fails(_argv: Sequence[str]) -> int:
        raise OSError("no such program")

    assert TextutilConverter(run=fails).convert(src, out, "docx") is None
    assert LibreOfficeConverter(run=fails).convert(src, out, "docx") is None
    assert not TextutilConverter("no-such-program-here").available()
    assert not LibreOfficeConverter("no-such-program-here").available()


@pytest.mark.skipif(shutil.which("textutil") is None, reason="textutil is a macOS tool")
def test_a_real_doc_file_is_read_through_textutil(tmp_path: Path) -> None:
    docx = build.build_docx(tmp_path / "agreement.docx")
    subprocess.run(["textutil", "-convert", "doc", str(docx), "-output", str(tmp_path / "agreement.doc")], check=True)  # noqa: S603, S607
    docx.unlink()
    result = build_docint_pipeline().build(entries_from_folder(tmp_path))
    assert result.rejected == ()
    assert [d.doc_type for d in result.documents] == ["doc"]
    assert result.chunks
    assert any("converted from .doc with textutil" in r.reason for r in result.review)


@pytest.fixture
def app() -> App:
    return build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))


def _folder(tmp_path: Path) -> Path:
    folder = tmp_path / "corpus"
    shutil.copytree(CORPUS, folder)
    return folder


def test_reingest_reads_only_what_is_new_or_changed_and_rebuilds_on_top(app: App, tmp_path: Path) -> None:
    d = app.docint
    assert d is not None
    folder = _folder(tmp_path)
    entries = entries_from_folder(folder)
    first = d.ops.reingest.run(entries)
    assert len(first.plan.new) == len(entries)
    assert first.refreshed
    assert any("entity graph rebuilt" in line for line in first.refreshed)
    assert any("communities rebuilt" in line for line in first.refreshed)
    stored = d.store.counts()
    # nothing changed: nothing is read and nothing is rebuilt
    quiet = d.ops.reingest.run(entries_from_folder(folder))
    assert quiet.plan.to_read == ()
    assert quiet.build is None
    assert quiet.refreshed == ()
    assert len(quiet.plan.unchanged) == len(entries)
    # one file changes
    target = next(p for p in folder.rglob("*.md") if p.name != "README.md")
    target.write_text(target.read_text() + "\n\nA new paragraph about escalation contacts.\n")
    changed = d.ops.reingest.run(entries_from_folder(folder))
    assert [e.path.name for e in changed.plan.changed] == [target.name]
    assert changed.build is not None
    assert len(changed.build.documents) == 1
    assert d.store.counts()["Document"] == stored["Document"]
    event = d.ops.auditor.events("reingest")[-1]
    assert (event.detail["new"], event.detail["changed"]) == (0, 1)


def test_reingest_reports_a_vanished_file_and_removes_it_only_on_request(app: App, tmp_path: Path) -> None:
    d = app.docint
    assert d is not None
    folder = _folder(tmp_path)
    d.ops.reingest.run(entries_from_folder(folder))
    gone = next(p for p in sorted(folder.rglob("*.md")))
    gone.unlink()
    plan = d.ops.reingest.plan(entries_from_folder(folder))
    assert len(plan.missing) == 1
    assert d.ops.reingest.run(entries_from_folder(folder)).removed == ()
    assert plan.missing[0] in {x.id for x in d.store.documents()}
    pruned = d.ops.reingest.run(entries_from_folder(folder), prune=True)
    assert pruned.removed == plan.missing
    assert plan.missing[0] not in {x.id for x in d.store.documents()}
    assert d.ops.auditor.events("delete")


def test_an_archive_is_unchanged_while_its_own_bytes_are_unchanged(app: App, tmp_path: Path) -> None:
    d = app.docint
    assert d is not None
    folder = tmp_path / "types"
    folder.mkdir()
    shutil.copy(ROOT / "data" / "docint" / "types" / "bundle.zip", folder / "bundle.zip")
    d.ops.reingest.run(entries_from_folder(folder))
    assert d.ops.reingest.plan(entries_from_folder(folder)).to_read == ()
    build.write_zip(folder / "bundle.zip", {"email.txt": "A different message.\n"})
    assert len(d.ops.reingest.plan(entries_from_folder(folder)).changed) == 1


def test_pruning_a_vanished_archive_removes_every_file_that_came_from_it(app: App, tmp_path: Path) -> None:
    d = app.docint
    assert d is not None
    folder = tmp_path / "types"
    folder.mkdir()
    shutil.copy(ROOT / "data" / "docint" / "types" / "bundle.zip", folder / "bundle.zip")
    d.ops.reingest.run(entries_from_folder(folder))
    assert {x.id for x in d.store.documents()} >= {"BUNDLE/EMAIL@1", "BUNDLE/CONTACTS@1"}
    (folder / "bundle.zip").unlink()
    result = d.ops.reingest.run(entries_from_folder(folder), prune=True)
    assert result.removed == ("BUNDLE@1",)
    assert not [x for x in d.store.documents() if x.id.startswith("BUNDLE")]


def test_the_reingest_command(app: App, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = _folder(tmp_path)

    def run(*words: str) -> str:
        capsys.readouterr()
        assert _run(_parser().parse_args(["docs", "reingest", *words]), app) == 0
        return capsys.readouterr().out

    assert "would read" in run(str(folder), "--dry-run")
    assert app.docint is not None
    assert app.docint.store.documents() == []
    out = run(str(folder))
    assert "new" in out
    assert "entity graph rebuilt" in out
    assert "nothing changed, nothing rebuilt" in run(str(folder))
    with pytest.raises(ValueError, match="is not a folder"):
        run(str(tmp_path / "nope"))


def test_unused_corpus_entry_type_is_importable() -> None:
    assert CorpusEntry(Path("x"), "K", "T").archive_sha is None


def test_the_pipeline_inspects_and_reads_one_file_without_storing(tmp_path: Path) -> None:
    note = tmp_path / "memo.md"
    note.write_text("# Memo\n\nPay within 30 days.\n")
    pipeline = build_docint_pipeline()
    assert pipeline.inspect(note).doc_type == "markdown"
    name, result = pipeline.read_blocks(note)
    assert name == "markdown"
    assert any("30 days" in b.text for b in result.blocks)
    bad = tmp_path / "tool.pdf"
    bad.write_bytes(b"MZ" + b"\x90" * 40)
    with pytest.raises(UnsupportedFormatError, match="executable"):
        pipeline.read_blocks(bad)
