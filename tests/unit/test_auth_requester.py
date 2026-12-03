"""Who is asking, proven: a checked sign-in becomes the requester; a typed name is only labeled stated mode."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from kg_poc.auth.model import Identity, SignInRequiredError
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.resolve import STATED, TOKEN, requester_for, stated_requester
from kg_poc.cli import _parser, _run, main
from kg_poc.cli.requester import attach_sign_in, requester_from
from kg_poc.composition import App, build_app
from kg_poc.config import ConfigError, Settings
from kg_poc.docint.access import Requester
from kg_poc.docint.qa.model import Rung
from kg_poc.wiring import auth as wiring_auth
from tests.contracts.docstore_contract import sample_build

NOTICE = "What is the notice period for the Globex contract?"  # GLOBEX-ORION@1: procurement and legal
RISK = "What is the single-source risk for Widget-X?"  # VENDOR-RISKS@1: risk and procurement


def who(user: str, *paths: str, sub: str = "", session: str = "s-1") -> Identity:
    return Identity(subject=sub or f"id-{user}", username=user, groups=frozenset(paths), session=session)


@pytest.fixture
def app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(sample_build())
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    app.docint.graph.communities.refresh()
    return app


# --- group paths to source groups ------------------------------------------------------------------------------------


def test_by_default_a_group_path_maps_to_the_same_name_without_inheritance() -> None:
    m = PrincipalMap.by_group_path().map(["/procurement", "/finance/ap", "/legal/"])
    assert m.groups == {"procurement", "finance/ap", "legal"}
    assert "finance" not in m.groups  # a member of /finance/ap is not a member of /finance
    assert PrincipalMap.by_group_path().map(["/"]).unmapped == {"/"}
    assert PrincipalMap.by_group_path().paths_for("legal") == {"/legal"}


def test_a_map_file_names_the_paths_and_other_paths_are_ignored_and_reported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    f = tmp_path / "map.json"
    f.write_text(json.dumps({"groups": {"finance": ["/finance", "/finance/ap"], "procurement": "/procurement"}}))
    pm = PrincipalMap.load(f)
    m = pm.map(["/finance/ap", "/sales", "/procurement"])
    assert m.groups == {"finance", "procurement"}  # the source grants /finance/ap through the map, explicitly
    assert m.unmapped == {"/sales"}
    assert "/sales" in caplog.text
    assert pm.paths_for("finance") == {"/finance", "/finance/ap"}
    assert pm.paths_for("legal") == frozenset()


@pytest.mark.parametrize(
    "body", ["{", "[]", '{"groups": 3}', '{"groups": {"x": "no-slash"}}', '{"groups": {" ": "/a"}}']
)
def test_a_bad_map_file_is_a_config_error(tmp_path: Path, body: str) -> None:
    f = tmp_path / "map.json"
    f.write_text(body)
    with pytest.raises(ConfigError, match="KG_PRINCIPAL_MAP"):
        wiring_auth.principal_map(Settings(principal_map=str(f)))
    with pytest.raises(ConfigError, match="could not be read"):
        wiring_auth.principal_map(Settings(principal_map=str(tmp_path / "missing.json")))


# --- requesters ------------------------------------------------------------------------------------------------------


def test_a_checked_identity_becomes_a_requester_labeled_token() -> None:
    r = requester_for(who("santosh", "/procurement", sub="u-1", session="s-9"), PrincipalMap.by_group_path())
    assert (r.user, r.groups, r.basis) == ("santosh", frozenset({"procurement"}), TOKEN)
    assert r.caller == "santosh (id u-1, session s-9)"
    assert requester_for(who("leo", session=""), PrincipalMap(), groups=["/legal"]).groups == {"legal"}
    assert requester_for(who("leo", session=""), PrincipalMap()).caller == "leo (id id-leo)"


def test_a_stated_requester_is_labeled_and_names_the_local_account() -> None:
    r = stated_requester("lena", ["legal", " "], "santosh")
    assert (r.user, r.groups, r.basis, r.caller) == ("lena", frozenset({"legal"}), STATED, "local account santosh")


def ns(**kw: object) -> argparse.Namespace:
    return argparse.Namespace(user=None, group=None, **kw)


def test_auto_uses_a_stated_name_when_given_and_the_sign_in_otherwise(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KG_USER", raising=False)
    monkeypatch.delenv("KG_GROUPS", raising=False)
    signed = Requester.of("santosh", ["procurement"], basis=TOKEN)
    args = ns()
    attach_sign_in(args, "auto", lambda: signed)
    assert requester_from(args) is signed
    args.user, args.group = "lena", ["legal"]
    stated = requester_from(args)
    assert stated.basis == STATED
    assert "as stated (not verified" in capsys.readouterr().err


def test_oidc_refuses_a_stated_name_and_stated_refuses_the_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KG_USER", "lena")
    args = ns()
    attach_sign_in(args, "oidc", lambda: Requester.of("santosh"))
    with pytest.raises(ConfigError, match="KG_AUTH=oidc accepts only a signed-in identity"):
        requester_from(args)
    monkeypatch.delenv("KG_USER")
    assert requester_from(args).user == "santosh"
    attach_sign_in(args, "stated", lambda: Requester.of("santosh"))
    with pytest.raises(ConfigError, match="who is asking"):
        requester_from(args)


def test_without_a_sign_in_the_command_says_how_to_sign_in(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KG_USER", raising=False)

    def not_signed_in(_settings: Settings) -> Requester:
        raise SignInRequiredError("not signed in; sign in with ./run.sh auth login")

    monkeypatch.setattr("kg_poc.cli.signed_in_requester", not_signed_in)
    assert main(["--offline", "docs", "ask", NOTICE]) == 2
    assert "not signed in" in capsys.readouterr().err


def test_signed_in_requester_maps_the_checked_identity() -> None:
    class Session:
        def identity(self) -> Identity:
            return who("ravi", "/risk")

    class Kit:
        session = Session()

    r = wiring_auth.signed_in_requester(Settings(), Kit())  # type: ignore[arg-type]
    assert (r.user, r.groups, r.basis) == ("ravi", frozenset({"risk"}), TOKEN)


def test_settings_check_the_auth_mode() -> None:
    assert Settings.from_env({"KG_AUTH": "OIDC"}).auth_mode == "oidc"
    with pytest.raises(ConfigError, match="KG_AUTH is 'ldap'"):
        Settings.from_env({"KG_AUTH": "ldap"})


# --- leakage: different users, same question, one process ------------------------------------------------------------


def _ask_as(app: App, identity: Identity, question: str) -> tuple[str, set[str]]:
    requester = requester_for(identity, PrincipalMap.by_group_path())
    answer = app.docint.qa.answerer.ask(question, requester=requester)
    return answer.text, {i.doc_id for i in answer.evidence}


def test_two_users_asking_the_same_question_get_only_their_own_documents_with_no_carry_over(app: App) -> None:
    santosh = who("santosh", "/procurement")
    leo = who("leo", "/legal")
    ravi = who("ravi", "/risk")
    dana = who("dana", "/finance/ap")
    results = {}
    for _round in range(2):  # interleaved and repeated: nothing one user saw may reach the next
        for identity in (santosh, ravi, leo, dana, ravi, santosh):
            results[(identity.username, _round)] = _ask_as(app, identity, RISK)
    for r in range(2):
        assert "VENDOR-RISKS@1" in results[("santosh", r)][1]
        assert "VENDOR-RISKS@1" in results[("ravi", r)][1]
        assert not any(d.startswith("VENDOR-RISKS") for d in results[("leo", r)][1])
        assert not any(d.startswith("VENDOR-RISKS") for d in results[("dana", r)][1])
    assert results[("leo", 0)] == results[("leo", 1)]
    notice_leo = app.docint.qa.answerer.ask(NOTICE, requester=requester_for(leo, PrincipalMap()))
    notice_ravi = app.docint.qa.answerer.ask(NOTICE, requester=requester_for(ravi, PrincipalMap()))
    assert "45 days" in notice_leo.text
    assert "45 days" not in notice_ravi.text
    assert notice_ravi.rung is Rung.DECLINE or not any(i.doc_id.startswith("GLOBEX") for i in notice_ravi.evidence)


def test_the_audit_trail_records_who_asked_as_whom_and_how(app: App) -> None:
    app.docint.qa.answerer.ask(NOTICE, requester=requester_for(who("ravi", "/risk", sub="u-r"), PrincipalMap()))
    app.docint.qa.answerer.ask(NOTICE, requester=stated_requester("lena", ["legal"], "santosh"))
    asks = app.docint.ops.auditor.events("ask")
    assert [(e.actor, e.detail["basis"]) for e in asks] == [("ravi", TOKEN), ("lena", STATED)]
    assert asks[0].detail["caller"] == "ravi (id u-r, session s-1)"
    assert asks[1].detail["caller"] == "local account santosh"
    denied = [e for e in app.docint.ops.auditor.events("access_denied") if e.actor == "ravi"]
    assert denied
    assert all(e.detail["basis"] == TOKEN for e in denied)
    assert "GLOBEX-ORION@1" in {i for e in denied for i in e.detail["ids"]}


def test_the_command_line_asks_as_the_signed_in_user(
    app: App, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("KG_USER", raising=False)
    args = _parser().parse_args(["docs", "ask", NOTICE])
    attach_sign_in(args, "auto", lambda: requester_for(who("leo", "/legal"), PrincipalMap()))
    assert _run(args, app) == 0
    assert "45 days" in capsys.readouterr().out
    attach_sign_in(args, "auto", lambda: requester_for(who("ravi", "/risk"), PrincipalMap()))
    assert _run(args, app) == 0
    assert "45 days" not in capsys.readouterr().out
