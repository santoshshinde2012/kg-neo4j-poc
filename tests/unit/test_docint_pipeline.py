"""The corpus pipeline: manifest, versions, duplicates, unsupported and broken files, review queue, the CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kg_poc.cli import main
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.memory_store import InMemoryDocStore
from kg_poc.docint.model import BlockKind, ReadResult
from kg_poc.docint.readers.markdown import MarkdownBlockReader, parse_markdown
from kg_poc.docint.registry import BlockReaderRegistry
from kg_poc.wiring.docint_ingest import build_docint_pipeline
from tests.contracts.docstore_contract import CORPUS, sample_build


def test_the_sample_corpus_builds_with_versions_comments_and_tables() -> None:
    build = sample_build()
    assert [d.id for d in build.documents] == [
        "ACME-SUPPLY@1",
        "ACME-SUPPLY@2",
        "GLOBEX-ORION@1",
        "ORION-SUPPLIER@1",
        "PROCUREMENT-POLICY@1",
        "PROCUREMENT-POLICY@2",
        "VENDOR-MASTER@1",
        "VENDOR-RISKS@1",
    ]
    assert not build.rejected
    assert build.counts()["Table"] == 6
    store = InMemoryDocStore()
    store.write(build)
    assert store.problems() == []


def test_a_duplicate_a_missing_reader_and_a_broken_reader_go_to_the_review_queue(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("# A\n\nSame text.")
    (tmp_path / "b.md").write_text("# A\n\nSame text.")
    (tmp_path / "c.xyz").write_bytes(b"\x00\x01" * 40)
    (tmp_path / "empty.md").write_text("\n\n")

    class Boom:
        name = "boom"
        file_types = frozenset({"text"})

        def read(self, path: Path) -> ReadResult:  # noqa: ARG002
            raise RuntimeError("corrupt")

    (tmp_path / "d.txt").write_text("x")
    pipeline = build_docint_pipeline([MarkdownBlockReader(), Boom()])
    build = pipeline.build(entries_from_folder(tmp_path))
    assert [d.key for d in build.documents] == ["A"]
    reasons = {Path(r.path).name: (r.stage, r.reason) for r in build.rejected}
    assert reasons["b.md"] == ("front-door", "duplicate of A@1")
    assert reasons["c.xyz"] == ("reader", "the content is not a recognized document type")
    assert reasons["d.txt"][1].startswith("reader failed: RuntimeError")
    assert reasons["empty.md"] == ("reader", "no readable content")


def test_two_readers_cannot_claim_the_same_file_type() -> None:
    with pytest.raises(ValueError, match="two readers claim"):
        BlockReaderRegistry([MarkdownBlockReader(), MarkdownBlockReader()])


def test_entries_use_the_manifest_and_fall_back_to_the_file_name(tmp_path: Path) -> None:
    (tmp_path / "x-y_z.md").write_text("# T\n\nText.")
    (tmp_path / "manifest.json").write_text(json.dumps({"documents": []}))
    (entry,) = entries_from_folder(tmp_path)
    assert (entry.key, entry.title, entry.version) == ("X-Y-Z", "X Y Z", "1")


def test_the_markdown_reader_finds_every_block_kind() -> None:
    text = (
        "# T\n\nA paragraph\nover two lines.\n\n1. one\n2. two\n\n```\ncode\n```\n\n$$\nE = mc^2\n$$\n\n"
        "| a | b |\n|:--|--:|\n| 1 | 2 |\n\n<!-- a note -->\n<!-- page 3 -->\nLast."
    )
    kinds = [(b.kind, b.page) for b in parse_markdown(text)]
    assert kinds == [
        (BlockKind.HEADING, 1),
        (BlockKind.PARAGRAPH, 1),
        (BlockKind.LIST, 1),
        (BlockKind.CODE, 1),
        (BlockKind.EQUATION, 1),
        (BlockKind.TABLE, 1),
        (BlockKind.COMMENT, 1),
        (BlockKind.PARAGRAPH, 3),
    ]
    assert parse_markdown("a\nb")[0].text == "a b"


def test_the_docs_commands_work_offline(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "docs", "ingest"]) == 0
    out = capsys.readouterr().out
    assert "documents read: 8, sent to review: 0" in out
    assert "integrity: ok (4 rules)" in out
    assert main(["--offline", "docs", "check"]) == 0
    assert main(["--offline", "docs", "show", "--as-of", "2026-03-15"]) == 0
    assert main(["--offline", "docs", "show"]) == 0
    assert main(["--offline", "docs", "ingest", str(CORPUS)]) == 0
    with pytest.raises(SystemExit):
        main(["--offline", "docs"])


def test_docs_show_one_document_and_errors(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "docs", "show", "--doc", "ACME-SUPPLY@1"]) == 1
    assert "no document 'ACME-SUPPLY@1'" in capsys.readouterr().err
    assert main(["--offline", "docs", "ingest", "/no/such/folder"]) == 1
    assert "is not a folder" in capsys.readouterr().err


def test_a_pipeline_with_extra_readers_is_one_argument_away() -> None:
    assert build_docint_pipeline([MarkdownBlockReader()]).build([]).documents == ()
