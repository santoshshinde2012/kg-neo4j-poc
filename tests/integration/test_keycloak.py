"""Sign-in against a real Keycloak (the throwaway ``keycloak-test`` of ``./run.sh integration``)."""

from __future__ import annotations

import base64
import json
import threading
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from keycloak_browser import sign_in
from kg_poc.adapters.auth.http import UrllibHttp
from kg_poc.adapters.auth.jwks import HttpSigningKeys
from kg_poc.adapters.auth.keycloak_admin import KeycloakMembership
from kg_poc.adapters.auth.oidc import OidcLogin
from kg_poc.api.app import create_api
from kg_poc.auth.membership import CachedMembership
from kg_poc.auth.model import LoginError, SignInRequiredError, TokenRejectedError, Tokens
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.session import SignIn
from kg_poc.auth.verify import JwtVerifier
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.wiring.api import corpus_of
from kg_poc.wiring.docint_ingest import build_docint_pipeline
from tests.contracts.docstore_contract import CORPUS
from tests.integration.keycloak_fixture import ThrowawayKeycloak, keycloak  # noqa: F401 - the fixture

pytestmark = pytest.mark.integration
RISK = "What is the single-source risk for Widget-X?"


class MemoryStore:
    def __init__(self) -> None:
        self.tokens: Tokens | None = None

    def load(self) -> Tokens | None:
        return self.tokens

    def save(self, tokens: Tokens) -> None:
        self.tokens = tokens

    def clear(self) -> None:
        self.tokens = None


def verifier_for(kc: ThrowawayKeycloak, clients: tuple[str, ...] = ()) -> JwtVerifier:
    login = OidcLogin(kc.issuer, "kgpoc-cli")
    keys = HttpSigningKeys(lambda: login.endpoint("jwks_uri"))
    return JwtVerifier(keys, issuer=kc.issuer, audience="kgpoc-api", clients=clients)


def claims(token: str) -> dict[str, Any]:
    return dict(json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==")))


def test_a_real_token_is_accepted_with_the_group_paths(keycloak: ThrowawayKeycloak) -> None:  # noqa: F811
    token = keycloak.password_token("dana")["access_token"]
    who = verifier_for(keycloak).verify(token)
    assert (who.username, who.groups, who.issuer) == ("dana", frozenset({"/finance/ap"}), keycloak.issuer)


def test_real_tokens_that_fail_a_check_are_refused(keycloak: ThrowawayKeycloak) -> None:  # noqa: F811
    v = verifier_for(keycloak)
    token = keycloak.password_token("santosh")["access_token"]
    head, _body, sig = token.split(".")
    forged = base64.urlsafe_b64encode(json.dumps({**claims(token), "groups": ["/risk"]}).encode()).rstrip(b"=")
    with pytest.raises(TokenRejectedError, match="bad signature"):
        v.verify(f"{head}.{forged.decode()}.{sig}")
    with pytest.raises(TokenRejectedError, match="wrong client"):
        verifier_for(keycloak, clients=("kgpoc-cli",)).verify(token)  # issued to kgpoc-tests
    other = JwtVerifier(v._keys, issuer=keycloak.issuer, audience="someone-else")
    with pytest.raises(TokenRejectedError, match="wrong audience"):
        other.verify(token)
    late = JwtVerifier(v._keys, issuer=keycloak.issuer, audience="kgpoc-api", clock=lambda: time.time() + 3600)
    with pytest.raises(TokenRejectedError, match="expired"):
        late.verify(token)
    id_token = keycloak.password_token("santosh")["id_token"]
    with pytest.raises(TokenRejectedError):
        v.verify(id_token)


def test_the_realm_never_hands_out_a_token_for_a_password_on_the_cli_client(keycloak: ThrowawayKeycloak) -> None:  # noqa: F811
    form = {"grant_type": "password", "client_id": "kgpoc-cli", "username": "santosh"}
    form["password"] = keycloak.passwords["santosh"]
    reply = keycloak.http.post(f"{keycloak.issuer}/protocol/openid-connect/token", form)
    assert reply.status in (400, 401)
    assert reply.body.get("error") == "unauthorized_client"


def test_browser_login_with_pkce_then_refresh_rotation_and_logout(keycloak: ThrowawayKeycloak) -> None:  # noqa: F811
    def browser(url: str) -> bool:
        threading.Thread(target=sign_in, args=(url, "leo", keycloak.passwords["leo"]), daemon=True).start()
        return True

    login = OidcLogin(keycloak.issuer, "kgpoc-cli", open_browser=browser, browser_timeout=30)
    store = MemoryStore()
    session = SignIn(login, store, verifier_for(keycloak, clients=("kgpoc-cli",)))
    who = session.login("browser", show_device=lambda _p: None, show_url=lambda _u: None)
    assert (who.username, who.groups, who.client) == ("leo", frozenset({"/legal"}), "kgpoc-cli")
    first = store.tokens
    assert first is not None
    fresh = login.refresh(first.refresh_token)
    with pytest.raises(LoginError, match="invalid_grant"):
        login.refresh(first.refresh_token)  # a used refresh token never works again
    store.save(fresh)
    assert session.logout() is True
    with pytest.raises(LoginError):
        login.refresh(fresh.refresh_token)  # sign-out ended the session
    with pytest.raises(SignInRequiredError):
        session.identity()


def test_device_login_approved_in_a_browser(keycloak: ThrowawayKeycloak) -> None:  # noqa: F811
    approved: list[str] = []

    def approve(prompt: Any) -> None:
        def run() -> None:
            approved.append(sign_in(prompt.verification_uri_complete, "ravi", keycloak.passwords["ravi"]))

        threading.Thread(target=run, daemon=True).start()

    login = OidcLogin(keycloak.issuer, "kgpoc-cli")
    tokens = login.device(approve)
    who = verifier_for(keycloak, clients=("kgpoc-cli",)).verify(tokens.access_token)
    assert (who.username, who.groups) == ("ravi", frozenset({"/risk"}))
    assert approved


def test_the_sync_account_reads_memberships_and_can_change_nothing(keycloak: ThrowawayKeycloak) -> None:  # noqa: F811
    live = KeycloakMembership(keycloak.issuer, "kgpoc-sync", keycloak.sync_secret)
    santosh = verifier_for(keycloak).verify(keycloak.password_token("santosh")["access_token"])
    assert live.membership(santosh).groups == {"/procurement"}
    token = live._service_token()
    http = UrllibHttp()
    import urllib.error
    import urllib.request

    def status(method: str, path: str, body: bytes | None = b"{}") -> int:
        request = urllib.request.Request(  # noqa: S310 - the loopback test server
            f"{keycloak.admin}{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as r:  # noqa: S310
                return int(r.status)
        except urllib.error.HTTPError as err:
            return err.code

    uid = keycloak.user_id("santosh")
    gid = keycloak.group_id("/risk")
    assert http.get(f"{keycloak.admin}/users/{uid}", headers={"Authorization": f"Bearer {token}"}).status == 200
    assert status("PUT", f"/users/{uid}", b'{"enabled": false}') == 403
    assert status("PUT", f"/users/{uid}/groups/{gid}", None) == 403
    assert status("POST", "/users", b'{"username": "mallory"}') == 403
    assert status("GET", "/events", None) == 403
    assert status("GET", "/clients", None) == 403


@pytest.fixture(scope="module")
def corpus_app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    app.docint.store.write(build_docint_pipeline().build(entries_from_folder(CORPUS)))
    app.docint.search.indexer.index_all()
    app.docint.graph.service.build()
    app.docint.graph.communities.refresh()
    return app


def test_the_api_with_real_tokens_removal_mid_session_and_a_disabled_account(
    keycloak: ThrowawayKeycloak,  # noqa: F811
    corpus_app: App,
) -> None:
    live = CachedMembership(KeycloakMembership(keycloak.issuer, "kgpoc-sync", keycloak.sync_secret), ttl=0)
    client = TestClient(create_api(corpus_of(corpus_app), verifier_for(keycloak), live, PrincipalMap()))

    def sees_risk(headers: dict[str, str]) -> bool:
        reply = client.post("/v1/ask", json={"question": RISK}, headers=headers)
        assert reply.status_code == 200, reply.text
        return any(e["doc_id"] == "VENDOR-RISKS@1" for e in reply.json()["evidence"])

    ravi = {"Authorization": f"Bearer {keycloak.password_token('ravi')['access_token']}"}
    leo = {"Authorization": f"Bearer {keycloak.password_token('leo')['access_token']}"}
    try:
        assert sees_risk(ravi)
        assert not sees_risk(leo)
        keycloak.set_member("ravi", "/risk", member=False)
        assert not sees_risk(ravi)  # the same token: the removal applies on the next request
        keycloak.set_member("ravi", "/risk", member=True)
        assert sees_risk(ravi)
        keycloak.set_enabled("ravi", enabled=False)
        assert client.post("/v1/ask", json={"question": RISK}, headers=ravi).status_code == 403
    finally:
        keycloak.set_member("ravi", "/risk", member=True)
        keycloak.set_enabled("ravi", enabled=True)
    assert client.post("/v1/ask", json={"question": RISK}, headers={"Authorization": "Bearer x.y.z"}).status_code == 401
