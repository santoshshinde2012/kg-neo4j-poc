"""Protection at intake: malware scanning, source access rules kept as metadata, and PII masking before indexing."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from kg_poc.cli import _parser, _run
from kg_poc.composition import build_app
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.acl import ChainedAcl, FileSystemAcl, ManifestAcl
from kg_poc.docint.corpus import CorpusEntry, entries_from_folder
from kg_poc.docint.frontdoor.scanners import (
    ClamAvScanner,
    ScannerCheck,
    ScanVerdict,
    StubScanner,
    clamav_available,
    clamav_ready,
)
from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.ollama_http import http_post
from kg_poc.docint.privacy.redaction import (
    DEFAULT_PII_DETECTORS,
    CardNumberDetector,
    EmailDetector,
    IbanDetector,
    NoRedaction,
    PatternRedactor,
    iban_ok,
    luhn_ok,
)
from kg_poc.wiring.docint_ingest import build_docint_pipeline, redactor_for, scanner_for
from tests.contracts.docstore_contract import CORPUS


def _redactor() -> PatternRedactor:
    return PatternRedactor([d() for d in DEFAULT_PII_DETECTORS])


def test_each_detector_masks_its_own_kind_and_leaves_business_data_alone() -> None:
    masked, found = _redactor().redact(
        "Anna anna.berg@abc.example, sales@abc.example, +44 20 7946 0958, card 4111 1111 1111 1111, "
        "SSN 123-45-6789, IBAN GB82 WEST 1234 5698 7654 32, tax GB123456789, order 20260101, 12,345.60 USD"
    )
    assert "[email]@abc.example" in masked
    assert "sales@abc.example" in masked
    assert "[phone]" in masked
    assert "[card number]" in masked
    assert "[national id]" in masked
    assert "[iban]" in masked
    assert "GB123456789" in masked
    assert "20260101" in masked
    assert "12,345.60" in masked
    assert found == Counter({"email": 1, "phone": 1, "card": 1, "national_id": 1, "iban": 1})
    again, none = _redactor().redact(masked)
    assert again == masked
    assert not none


def test_checksums_keep_ordinary_numbers_from_being_masked() -> None:
    assert luhn_ok("4111111111111111")
    assert not luhn_ok("4111111111111112")
    assert iban_ok("GB82 WEST 1234 5698 7654 32")
    assert not iban_ok("GB00 WEST 1234 5698 7654 32")
    assert CardNumberDetector().find("number 4111 1111 1111 1112") == []
    assert IbanDetector().find("GB00 WEST 1234 5698 7654 32") == []
    assert EmailDetector().kind == "email"


def test_blocks_are_masked_in_text_cells_and_captions_and_the_counts_are_reported() -> None:
    blocks = [
        Block(BlockKind.PARAGRAPH, "Write to anna.berg@abc.example"),
        Block(BlockKind.TABLE, "", rows=(("Name", "Phone"), ("Anna", "+44 20 7946 0958"))),
        Block(BlockKind.FIGURE, "", caption="Contact bob.lee@globex.example", points=(("a", 1.0),)),
    ]
    out, found = _redactor().redact_blocks(blocks)
    assert out[0].text == "Write to [email]@abc.example"
    assert out[1].rows[1] == ("Anna", "[phone]")
    assert out[2].caption == "Contact [email]@globex.example"
    assert out[2].points == (("a", 1.0),)
    assert found == Counter({"email": 2, "phone": 1})
    same, nothing = NoRedaction().redact_blocks(blocks)
    assert same == blocks
    assert NoRedaction().redact("x@y.example") == ("x@y.example", Counter())
    assert not nothing


def test_the_pipeline_masks_before_indexing_keeps_the_source_and_records_what_was_masked(tmp_path: Path) -> None:
    source = tmp_path / "contacts.md"
    source.write_text("# Contacts\n\n## Team\n\nCall Anna on +44 20 7946 0958 or anna.berg@abc.example.\n")
    manifest = {"documents": [{"file": "contacts.md", "key": "CONTACTS", "title": "Contacts", "acl": ["group:hr"]}]}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    pipeline = build_docint_pipeline(redactor=_redactor())
    build = pipeline.build(entries_from_folder(tmp_path))
    text = " ".join(c.text for c in build.chunks)
    assert "anna.berg" not in text
    assert "+44" not in text
    assert "[phone]" in text
    assert "Anna" in text
    assert "anna.berg@abc.example" in source.read_text()  # the original stays in the source store
    doc = build.documents[0]
    assert doc.pii_masked == {"email": 1, "phone": 1}
    assert "group:hr" in doc.acl
    assert any(a.startswith("fs-owner:") for a in doc.acl)
    assert any(a.startswith("fs-mode:") for a in doc.acl)
    assert any("masked 1 email, 1 phone before indexing" in n for n in build.notes)


def test_the_sample_corpus_loses_nothing_to_masking() -> None:
    build = build_docint_pipeline(redactor=_redactor()).build(entries_from_folder(CORPUS))
    assert all(not d.pii_masked for d in build.documents)
    plain = build_docint_pipeline().build(entries_from_folder(CORPUS))
    assert [c.text for c in build.chunks] == [c.text for c in plain.chunks]


def test_access_rules_are_read_from_the_manifest_and_the_file_system(tmp_path: Path) -> None:
    path = tmp_path / "a.md"
    path.write_text("# A\n\ntext")
    entry = CorpusEntry(path, "A", "A", acl=("user:alice", "group:ops"))
    assert ManifestAcl().read(entry) == ("user:alice", "group:ops")
    assert FileSystemAcl().read(entry)[0].startswith("fs-owner:")
    chained = ChainedAcl(ManifestAcl(), ManifestAcl(), FileSystemAcl()).read(entry)
    assert chained[:2] == ("user:alice", "group:ops")
    assert len(chained) == 4


def test_clamav_verdicts_and_the_check_that_holds_unscanned_files(tmp_path: Path) -> None:
    path = tmp_path / "x.pdf"
    path.write_bytes(b"data")
    calls: list[Sequence[str]] = []

    def run(code: int, out: str = "") -> Callable[[Sequence[str]], tuple[int, str]]:
        def inner(argv: Sequence[str]) -> tuple[int, str]:
            calls.append(argv)
            return code, out

        return inner

    assert ClamAvScanner(run=run(0)).scan(path).clean
    assert calls[0][-1] == str(path)
    assert "--no-summary" in calls[0]
    infected = ClamAvScanner(run=run(1, f"{path}: Win.Test.EICAR_HDB-1 FOUND\n")).scan(path)
    assert not infected.clean
    assert infected.detail == "Win.Test.EICAR_HDB-1"
    broken = ClamAvScanner(run=run(2)).scan(path)
    assert not broken.clean
    assert not broken.scanned

    def missing(argv: Sequence[str]) -> tuple[int, str]:
        raise FileNotFoundError(argv[0])

    assert not ClamAvScanner(run=missing).scan(path).scanned
    assert ScannerCheck(ClamAvScanner(run=run(0))).check(path, "pdf") is None
    assert "malware found (Win.Test.EICAR_HDB-1)" in (
        ScannerCheck(ClamAvScanner(run=run(1, "x: Win.Test.EICAR_HDB-1 FOUND"))).check(path, "pdf") or ""
    )
    assert "held until it can be scanned" in (ScannerCheck(ClamAvScanner(run=run(2))).check(path, "pdf") or "")
    stub = StubScanner().scan(path)
    assert stub.clean
    assert not stub.scanned
    assert ScannerCheck(StubScanner()).check(path, "pdf") is None
    assert clamav_available(lambda _n: "/usr/bin/clamscan")
    assert not clamav_available(lambda _n: None)


def test_a_file_the_scanner_rejects_never_reaches_a_reader(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("# A\n\nhello there")

    class Infected:
        name = "fake"

        def scan(self, path: Path) -> ScanVerdict:  # noqa: ARG002
            return ScanVerdict(False, "Test.Virus")

    build = build_docint_pipeline(scanner=Infected()).build(entries_from_folder(tmp_path))
    assert not build.documents
    assert build.rejected[0].stage == "front-door"
    assert "malware found (Test.Virus)" in build.rejected[0].reason


def test_settings_choose_the_scanner_and_the_masking() -> None:
    assert isinstance(redactor_for(Settings(pii="on")), PatternRedactor)
    assert isinstance(redactor_for(Settings(pii="off")), NoRedaction)
    assert isinstance(scanner_for(Settings(malware_scanner="clamav")), ClamAvScanner)
    assert isinstance(scanner_for(Settings(malware_scanner="stub")), StubScanner)
    assert scanner_for(Settings(malware_scanner="signature")) is None
    with pytest.raises(ConfigError, match="KG_PII"):
        Settings.from_env({"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword", "KG_PII": "maybe"})
    with pytest.raises(ConfigError, match="KG_MALWARE_SCANNER"):
        Settings.from_env({"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword", "KG_MALWARE_SCANNER": "x"})


def test_the_redact_command_and_the_document_detail(capsys: pytest.CaptureFixture[str]) -> None:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    assert app.docint is not None
    assert _run(_parser().parse_args(["docs", "redact", "Mail bob.lee@abc.example now"]), app) == 0
    out = capsys.readouterr().out
    assert "Mail [email]@abc.example now" in out
    assert "masked: 1 email" in out
    assert _run(_parser().parse_args(["docs", "redact", "nothing here"]), app) == 0
    assert "masked: nothing" in capsys.readouterr().out
    assert _run(_parser().parse_args(["docs", "ingest"]), app) == 0
    capsys.readouterr()
    assert _run(_parser().parse_args(["docs", "show", "--doc", "ACME-SUPPLY@1"]), app) == 0
    assert "source access rules (stored, not enforced): fs-owner:" in capsys.readouterr().out


def test_auto_uses_clamav_only_when_it_can_scan() -> None:
    which = lambda _n: "/usr/bin/clamscan"  # noqa: E731
    assert clamav_ready(which, lambda _argv: (0, "OK"))
    assert not clamav_ready(which, lambda _argv: (2, "No supported database files found"))
    assert not clamav_ready(lambda _n: None, lambda _argv: (0, ""))

    def broken(_argv: object) -> tuple[int, str]:
        raise OSError("gone")

    assert not clamav_ready(which, broken)


def test_the_model_service_address_must_be_http_or_https() -> None:
    base = {"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword"}
    with pytest.raises(ConfigError, match="KG_OLLAMA_URL"):
        Settings.from_env({**base, "KG_OLLAMA_URL": "file:///etc/passwd"})
    assert Settings.from_env({**base, "KG_OLLAMA_URL": "http://localhost:11434"}).ollama_url.startswith("http://")
    with pytest.raises(ValueError, match="only http and https"):
        http_post("file:///etc/passwd", {})
