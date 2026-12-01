"""The spend cap: a run whose estimated cost is over the limit stops before it starts, with a clear message."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import pytest

from kg_poc.cli import main
from kg_poc.cli.failure import OVER_BUDGET, failure_status
from kg_poc.composition import App, build_app
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.corpus import CorpusEntry, entries_from_folder
from kg_poc.docint.ops.audit import AuditEvent
from kg_poc.docint.ops.spend import AuditedCostRate, FilePageCounter, SpendCapError, SpendGuard

CORPUS = Path(__file__).resolve().parents[2] / "data" / "docint" / "corpus"
SETTINGS = {"KG_BACKEND": "memory", "KG_PASSAGE_STORE": "memory-keyword"}


class _Pages:
    def pages(self, path: Path) -> int:  # noqa: ARG002
        return 100


class _Rate:
    def __init__(self, value: float | None) -> None:
        self.value = value

    def per_1000_pages(self) -> float | None:
        return self.value


def _entry(name: str = "a.txt") -> CorpusEntry:
    return CorpusEntry(path=Path(name), key="a", title="A", version="1")


def _ingest_event(pages: int, seconds: float) -> AuditEvent:
    return AuditEvent("2026-12-01T00:00:00+00:00", "user", "ingest", "corpus", {"pages": pages, "seconds": seconds})


def test_the_cost_rate_is_what_earlier_ingests_measured() -> None:
    events = [_ingest_event(1000, 36.0), _ingest_event(1000, 36.0)]
    rate = AuditedCostRate(lambda: events, 0.10).per_1000_pages()
    assert rate == pytest.approx(0.001)  # 36 s is 0.01 hours, at $0.10 per hour, for 1,000 pages
    assert AuditedCostRate(list, 0.10).per_1000_pages() is None


def test_an_estimate_over_the_cap_stops_the_run_with_a_message_that_says_why() -> None:
    guard = SpendGuard(0.01, _Pages(), _Rate(1.0))  # 100 pages at $1 per 1,000 is $0.10
    with pytest.raises(SpendCapError) as stopped:
        guard.check([_entry()], "ingest")
    message = str(stopped.value)
    assert "ingest stopped before it started" in message
    assert "100 page(s)" in message
    assert "$0.100000" in message
    assert "spend cap of $0.010000" in message
    assert "Nothing was read or written" in message
    assert "KG_SPEND_CAP" in message


def test_an_estimate_at_or_under_the_cap_goes_ahead() -> None:
    assert SpendGuard(0.10, _Pages(), _Rate(1.0)).check([_entry()], "ingest").dollars == pytest.approx(0.10)
    assert SpendGuard(1.0, _Pages(), _Rate(1.0)).check([_entry()], "ingest").pages == 100


def test_no_cap_means_no_limit_and_no_history_means_no_estimate() -> None:
    assert SpendGuard(None, _Pages(), _Rate(1000.0)).check([_entry()], "ingest").dollars == pytest.approx(100.0)
    unknown = SpendGuard(0.0, _Pages(), _Rate(None)).check([_entry()], "ingest")
    assert unknown.dollars is None, "nothing measured yet, so there is nothing to compare with the cap"
    assert SpendGuard(0.0, _Pages(), _Rate(0.0)).check([_entry()], "ingest").dollars == 0.0


def test_pages_are_counted_without_reading_the_content(tmp_path: Path) -> None:
    pdf = next(Path(__file__).resolve().parents[2].glob("data/docint/types/*.pdf"))
    assert FilePageCounter().pages(pdf) >= 1
    deck = tmp_path / "deck.pptx"
    with zipfile.ZipFile(deck, "w") as z:
        for n in (1, 2, 3):
            z.writestr(f"ppt/slides/slide{n}.xml", "<x/>")
    assert FilePageCounter().pages(deck) == 3
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf")
    assert FilePageCounter().pages(broken) == 1
    text = tmp_path / "a.txt"
    text.write_text("x")
    assert FilePageCounter().pages(text) == 1


def test_the_setting_is_read_checked_and_optional() -> None:
    assert Settings.from_env(SETTINGS).spend_cap is None
    assert Settings.from_env({**SETTINGS, "KG_SPEND_CAP": ""}).spend_cap is None
    assert Settings.from_env({**SETTINGS, "KG_SPEND_CAP": "0.25"}).spend_cap == 0.25
    assert Settings.from_env({**SETTINGS, "KG_SPEND_CAP": "0"}).spend_cap == 0.0
    for bad in ("lots", "-1", "nan", "inf"):
        with pytest.raises(ConfigError, match="KG_SPEND_CAP"):
            Settings.from_env({**SETTINGS, "KG_SPEND_CAP": bad})


def _app(cap: float | None) -> App:
    return build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct", spend_cap=cap))


def test_ingest_over_the_cap_writes_nothing_and_a_run_within_it_goes_ahead(tmp_path: Path) -> None:
    folder = tmp_path / "corpus"
    shutil.copytree(CORPUS, folder)
    app = _app(0.0)
    d = app.docint
    d.ops.ingest.ingest(folder)  # no history yet, so there is nothing to compare with the cap
    assert d.store.counts()["Document"] > 0
    first = d.store.counts()
    # Every ingest records pages and seconds; make that history cost something so the estimate is above zero.
    d.ops.auditor.log("ingest", "corpus", pages=1, seconds=3600.0)
    with pytest.raises(SpendCapError, match="over the spend cap"):
        d.ops.ingest.ingest(folder)
    assert d.store.counts() == first, "a stopped run touches nothing"
    assert len(d.ops.auditor.events("ingest")) == 2, "and records no run"


def test_reingest_over_the_cap_reads_nothing(tmp_path: Path) -> None:
    folder = tmp_path / "corpus"
    shutil.copytree(CORPUS, folder)
    d = _app(0.0).docint
    d.ops.auditor.log("ingest", "corpus", pages=1, seconds=3600.0)
    entries = entries_from_folder(folder)
    with pytest.raises(SpendCapError):
        d.ops.reingest.run(entries)
    assert d.store.counts()["Document"] == 0
    assert d.ops.auditor.events("reingest") == []
    assert d.ops.reingest.plan(entries).to_read, "planning is free and still works"


def test_the_exit_code_for_a_stopped_run_is_its_own() -> None:
    status, message = failure_status(SpendCapError("ingest stopped before it started"), "")
    assert status == OVER_BUDGET == 3
    assert message == "ingest stopped before it started"


def test_the_command_line_stops_with_exit_status_3_and_a_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "corpus"
    shutil.copytree(CORPUS, folder)
    app = _app(0.0)
    app.docint.ops.auditor.log("ingest", "corpus", pages=1, seconds=3600.0)  # an earlier, slow ingest

    def same_app(settings: Settings, **_: object) -> App:  # the offline app keeps no history between commands
        assert settings.spend_cap == 0.0
        return app

    monkeypatch.setattr("kg_poc.cli.build_app", same_app)
    monkeypatch.setenv("KG_SPEND_CAP", "0")
    assert main(["--offline", "docs", "ingest", str(folder)]) == 3
    assert "over the spend cap" in capsys.readouterr().err
    assert app.docint.store.counts()["Document"] == 0
