"""A change in the source's rights reaches the stored rules without re-reading the text, and every question at once."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from kg_poc.auth.model import Identity
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.resolve import requester_for
from kg_poc.cli import _parser, _run
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.ops.acl_refresh import AclChange, AclRefresher, render
from kg_poc.wiring.docint_ingest import source_acl
from tests.contracts.docstore_contract import CORPUS, sample_build

RISK = "What is the single-source risk for Widget-X?"  # VENDOR-RISKS@1: risk and procurement


@pytest.fixture
def app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    app.docint.graph.communities.refresh()
    return app


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "corpus"
    shutil.copytree(CORPUS, folder)
    return folder


def set_rules(folder: Path, file: str, acl: list[str]) -> None:
    manifest = folder / "manifest.json"
    data = json.loads(manifest.read_text())
    for d in data["documents"]:
        if d["file"] == file:
            d["acl"] = acl
    manifest.write_text(json.dumps(data))


def sees_risk(app: App, user: str, path: str) -> bool:
    identity = Identity(subject=f"id-{user}", username=user, groups=frozenset({path}))
    answer = app.docint.qa.answerer.ask(RISK, requester=requester_for(identity, PrincipalMap()))
    return any(i.doc_id == "VENDOR-RISKS@1" for i in answer.evidence)


def test_a_rights_change_at_the_source_applies_to_the_next_question(app: App, source: Path) -> None:
    assert sees_risk(app, "santosh", "/procurement")
    assert not sees_risk(app, "leo", "/legal")
    set_rules(source, "vendor-risk-register.md", ["group:risk", "group:legal"])
    result = app.docint.ops.acl.refresh(source, actor="santosh")
    assert [c.doc_id for c in result.changes] == ["VENDOR-RISKS@1"]
    change = result.changes[0]
    assert change.added == ("group:legal",)
    assert change.removed == ("group:procurement",)
    assert not sees_risk(app, "santosh", "/procurement")  # no re-ingest, no restart
    assert sees_risk(app, "leo", "/legal")
    assert sees_risk(app, "ravi", "/risk")
    events = app.docint.ops.auditor.events("acl_change")
    assert [(e.subject, e.actor) for e in events] == [("VENDOR-RISKS@1", "santosh")]
    assert events[0].detail["removed"] == ["group:procurement"]
    again = app.docint.ops.acl.refresh(source)
    assert again.changes == ()
    assert again.unchanged == len(app.docint.store.documents())


def test_a_dry_run_shows_the_change_and_changes_nothing(app: App, source: Path) -> None:
    set_rules(source, "vendor-risk-register.md", ["group:risk"])
    result = app.docint.ops.acl.refresh(source, dry_run=True)
    assert len(result.changes) == 1
    assert "would update VENDOR-RISKS@1" in render(result)
    assert sees_risk(app, "santosh", "/procurement")
    assert app.docint.ops.auditor.events("acl_change") == []


def test_documents_gone_from_the_source_are_reported_and_left_alone(app: App, source: Path) -> None:
    (source / "vendor-master-data.md").unlink()
    result = app.docint.ops.acl.refresh(source)
    assert result.not_in_source == ("VENDOR-MASTER@1",)
    assert "not in the source folder" in render(result)


def test_groups_no_sign_in_group_grants_are_warned_about(app: App, source: Path) -> None:
    pm = PrincipalMap.from_groups({"procurement": "/procurement", "legal": "/legal", "risk": "/risk"})
    refresher = AclRefresher(
        app.docint.store, app.docint.store, source_acl(), app.docint.ops.auditor, lambda g: bool(pm.paths_for(g))
    )
    result = refresher.refresh(source, dry_run=True)
    assert result.unresolved == ("group:finance",)
    assert "warning: group:finance is granted by no sign-in group" in render(result)


def test_render_lists_added_and_removed_rules() -> None:
    from kg_poc.docint.ops.acl_refresh import AclRefresh

    result = AclRefresh((AclChange("D@1", ("public",), ()),), 0, (), (), applied=True)
    text = render(result)
    assert not result.in_sync
    assert AclRefresh((), 3, (), (), applied=False).in_sync
    assert "updated D@1: public -> (none)" in text
    assert "removed: public" in text


def test_the_command_refreshes_from_a_folder(app: App, source: Path, capsys: pytest.CaptureFixture[str]) -> None:
    set_rules(source, "vendor-risk-register.md", ["group:risk"])
    assert _run(_parser().parse_args(["docs", "acl-refresh", str(source), "--dry-run"]), app) == 0
    assert "would update VENDOR-RISKS@1" in capsys.readouterr().out
    assert _run(_parser().parse_args(["docs", "acl-refresh", str(source), "--by", "ops"]), app) == 0
    assert "updated VENDOR-RISKS@1" in capsys.readouterr().out
    with pytest.raises(ValueError, match="no folder"):
        _run(_parser().parse_args(["docs", "acl-refresh", str(source / "nope")]), app)
    assert _run(_parser().parse_args(["docs", "acl-refresh"]), app) == 0  # the default folder: the original rules
    assert "updated VENDOR-RISKS@1" in capsys.readouterr().out


def test_the_store_refuses_rules_for_an_unknown_document(app: App) -> None:
    with pytest.raises(KeyError):
        app.docint.store.set_acl("NOPE@1", ["public"])


def test_a_map_file_turns_on_the_unresolved_check(tmp_path: Path) -> None:
    from kg_poc.wiring.auth import group_resolver

    assert group_resolver(Settings()) is None
    f = tmp_path / "map.json"
    f.write_text(json.dumps({"groups": {"risk": "/risk"}}))
    resolves = group_resolver(Settings(principal_map=str(f)))
    assert resolves is not None
    assert resolves("risk")
    assert not resolves("finance")


def test_check_reports_drift_with_status_1_and_changes_nothing(
    app: App, source: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(_parser().parse_args(["docs", "acl-refresh", str(source), "--check"]), app) == 0
    assert "in sync: the stored access rules match the source" in capsys.readouterr().out
    set_rules(source, "vendor-risk-register.md", ["group:risk", "group:legal"])
    assert _run(_parser().parse_args(["docs", "acl-refresh", str(source), "--check"]), app) == 1
    out = capsys.readouterr().out
    assert "would update VENDOR-RISKS@1" in out
    assert "drift: 1 stored document(s) differ from the source" in out
    assert sees_risk(app, "santosh", "/procurement")  # nothing was applied
    assert not sees_risk(app, "leo", "/legal")
    assert app.docint.ops.auditor.events("acl_change") == []
