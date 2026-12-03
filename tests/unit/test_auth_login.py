"""The command-line login: device code and browser flows, refresh, sign-out and the credential store."""

# ruff: noqa: ARG001, ARG002, PLR0911 - the fakes keep the signatures of the ports they stand in for

from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import json
import threading
import time
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any

import keyring.backend
import keyring.errors
import pytest

from kg_poc.adapters.auth.http import Reply, UrllibHttp, _json
from kg_poc.adapters.auth.keyring_store import KeyringTokenStore
from kg_poc.adapters.auth.oidc import OidcLogin, pkce_pair
from kg_poc.auth.model import AuthError, DevicePrompt, LoginError, SignInRequiredError, Tokens
from kg_poc.auth.session import SignIn
from kg_poc.auth.verify import JwtVerifier
from kg_poc.cli import auth as cli_auth
from kg_poc.cli import main
from kg_poc.config import ConfigError, Settings
from kg_poc.wiring.auth import SignInKit, build_sign_in
from tests.tokens import AUDIENCE, CLIENT, ISSUER, FakeIssuer

ENDPOINTS = {
    "issuer": ISSUER,
    "token_endpoint": f"{ISSUER}/protocol/openid-connect/token",
    "device_authorization_endpoint": f"{ISSUER}/protocol/openid-connect/auth/device",
    "authorization_endpoint": f"{ISSUER}/protocol/openid-connect/auth",
    "revocation_endpoint": f"{ISSUER}/protocol/openid-connect/revoke",
    "jwks_uri": f"{ISSUER}/protocol/openid-connect/certs",
}


class FakeKeycloak:
    """Answers the OIDC endpoints the way Keycloak does, for one user."""

    def __init__(self, idp: FakeIssuer, user: str = "santosh", groups: tuple[str, ...] = ("/procurement",)) -> None:
        self.idp, self.user, self.groups = idp, user, groups
        self.pending = 2  # polls answered with authorization_pending before approval
        self.slow_down_once = True
        self.device_error = ""
        self.refresh_error = ""
        self.revoked: list[str] = []
        self.forms: list[dict[str, str]] = []
        self.challenge = ""
        self.discovery: dict[str, object] = dict(ENDPOINTS)
        self.serial = 0

    def get(self, url: str, *, headers: Mapping[str, str] | None = None) -> Reply:
        if url.endswith("/.well-known/openid-configuration"):
            return Reply(200, self.discovery)
        if url == ENDPOINTS["jwks_uri"]:
            return Reply(200, self.idp.jwks())
        return Reply(404, {})

    def _grant(self) -> Reply:
        self.serial += 1
        token = self.idp.token(self.idp.claims(self.user, self.groups, jti=f"j-{self.serial}"))
        body = {"access_token": token, "token_type": "Bearer", "expires_in": 300, "refresh_expires_in": 1800}
        return Reply(200, body | {"refresh_token": f"r-{self.serial}"})

    def post(self, url: str, form: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Reply:
        form = dict(form)
        self.forms.append(form)
        if url == ENDPOINTS["device_authorization_endpoint"]:
            if form.get("code_challenge_method") != "S256":
                return Reply(400, {"error": "invalid_request", "error_description": "Missing parameter"})
            self.challenge = form["code_challenge"]
            return Reply(
                200,
                {
                    "device_code": "dc",
                    "user_code": "ABCD-EFGH",
                    "verification_uri": f"{ISSUER}/device",
                    "verification_uri_complete": f"{ISSUER}/device?user_code=ABCD-EFGH",
                    "expires_in": 600,
                    "interval": 5,
                },
            )
        if url == ENDPOINTS["revocation_endpoint"]:
            self.revoked.append(form["token"])
            return Reply(200, {})
        grant = form.get("grant_type")
        if grant == "urn:ietf:params:oauth:grant-type:device_code":
            verifier = form.get("code_verifier", "")
            digest = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
            if digest != self.challenge:
                return Reply(400, {"error": "invalid_grant", "error_description": "PKCE verification failed"})
            if self.device_error:
                return Reply(400, {"error": self.device_error})
            if self.slow_down_once:
                self.slow_down_once = False
                return Reply(400, {"error": "slow_down"})
            if self.pending:
                self.pending -= 1
                return Reply(400, {"error": "authorization_pending"})
            return self._grant()
        if grant == "authorization_code":
            verifier = form.get("code_verifier", "")
            digest = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
            if form.get("code") != "the-code" or digest != self.challenge:
                return Reply(400, {"error": "invalid_grant", "error_description": "Code not valid"})
            return self._grant()
        if grant == "refresh_token":
            if self.refresh_error:
                return Reply(400, {"error": self.refresh_error, "error_description": "Token is not active"})
            return self._grant()
        return Reply(400, {"error": "unsupported_grant_type"})


class Clock:
    def __init__(self, now: float = 1_000_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class MemoryStore:
    def __init__(self) -> None:
        self.tokens: Tokens | None = None

    def load(self) -> Tokens | None:
        return self.tokens

    def save(self, tokens: Tokens) -> None:
        self.tokens = tokens

    def clear(self) -> None:
        self.tokens = None


@pytest.fixture
def idp() -> FakeIssuer:
    return FakeIssuer()


def login_for(kc: FakeKeycloak, clock: Clock | None = None, **kw: Any) -> OidcLogin:
    c = clock or Clock()
    return OidcLogin(ISSUER, CLIENT, http=kc, sleep=c.sleep, clock=c, **kw)


# --- device code ---------------------------------------------------------------------------------------------------


def test_device_login_uses_pkce_waits_through_pending_and_slow_down(idp: FakeIssuer) -> None:
    kc, clock = FakeKeycloak(idp), Clock()
    shown: list[DevicePrompt] = []
    start = clock.now
    tokens = login_for(kc, clock).device(shown.append)
    assert shown[0].user_code == "ABCD-EFGH"
    assert shown[0].verification_uri_complete.endswith("user_code=ABCD-EFGH")
    assert tokens.refresh_token == "r-1"
    assert tokens.expires_at == clock.now + 300
    assert clock.now - start == 5 + 10 + 10 + 10  # slow_down adds five seconds to every later poll
    assert all(f.get("client_id") == CLIENT for f in kc.forms)
    assert not any("password" in f or "client_secret" in f for f in kc.forms)


@pytest.mark.parametrize(
    ("error", "message"),
    [("access_denied", "denied"), ("expired_token", "expired"), ("invalid_client", "invalid_client")],
)
def test_device_login_stops_on_denial_expiry_or_error(idp: FakeIssuer, error: str, message: str) -> None:
    kc = FakeKeycloak(idp)
    kc.device_error = error
    with pytest.raises(LoginError, match=message):
        login_for(kc).device(lambda _p: None)


def test_device_login_gives_up_when_the_code_runs_out(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)
    kc.pending = 10_000
    with pytest.raises(LoginError, match="expired before it was approved"):
        login_for(kc).device(lambda _p: None)


def test_device_login_reports_a_refused_start(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)

    class NoPkce(FakeKeycloak):
        pass

    original = kc.post

    def refusing(url: str, form: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Reply:
        return Reply(401, {"error": "unauthorized_client"}) if url.endswith("/device") else original(url, form)

    kc.post = refusing  # type: ignore[method-assign]
    with pytest.raises(LoginError, match="could not start: unauthorized_client"):
        login_for(kc).device(lambda _p: None)


# --- discovery and transport ---------------------------------------------------------------------------------------


def test_discovery_must_name_the_same_issuer_and_safe_endpoints(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)
    kc.discovery = {**ENDPOINTS, "issuer": "http://127.0.0.1:18080/realms/other"}
    with pytest.raises(LoginError, match="not an OpenID Connect issuer"):
        login_for(kc).endpoint("token_endpoint")
    kc.discovery = {**ENDPOINTS, "token_endpoint": "http://evil.example/token"}
    with pytest.raises(ValueError, match="https"):
        login_for(kc).endpoint("token_endpoint")
    kc.discovery = {k: v for k, v in ENDPOINTS.items() if k != "revocation_endpoint"}
    with pytest.raises(LoginError, match="does not offer revocation_endpoint"):
        login_for(kc).endpoint("revocation_endpoint")


def test_an_unreachable_provider_is_a_login_error() -> None:
    class Down:
        def get(self, url: str, *, headers: Mapping[str, str] | None = None) -> Reply:
            raise ConnectionRefusedError

        def post(self, url: str, form: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Reply:
            raise ConnectionRefusedError

    with pytest.raises(LoginError, match="did not answer"):
        OidcLogin(ISSUER, CLIENT, http=Down()).device(lambda _p: None)


def test_the_issuer_must_be_https_or_loopback() -> None:
    with pytest.raises(ValueError, match="KG_OIDC_ISSUER"):
        OidcLogin("http://idp.example.com/realms/kgpoc", CLIENT)


def test_a_reply_without_a_bearer_token_is_refused(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)
    kc._grant = lambda: Reply(200, {"access_token": "x", "token_type": "mac"})  # type: ignore[method-assign]
    with pytest.raises(LoginError, match="bearer"):
        login_for(kc).refresh("r")


def test_pkce_pairs_are_random_and_s256() -> None:
    v1, c1 = pkce_pair()
    v2, _ = pkce_pair()
    assert v1 != v2
    assert 43 <= len(v1) <= 128
    assert c1 == base64.urlsafe_b64encode(hashlib.sha256(v1.encode()).digest()).rstrip(b"=").decode()


def test_urllib_http_reads_json_and_error_bodies_and_sends_forms() -> None:
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200 if self.path == "/ok" else 400)
            self.end_headers()
            self.wfile.write(b'{"a": 1}' if self.path == "/ok" else b'{"error": "bad"}')

        def do_POST(self) -> None:
            seen.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"[1, 2]")

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        http = UrllibHttp(timeout=5)
        assert http.get(f"{base}/ok") == Reply(200, {"a": 1})
        assert http.get(f"{base}/bad") == Reply(400, {"error": "bad"})
        assert http.post(f"{base}/p", {"x": "1 2"}) == Reply(200, {"items": [1, 2]})
        assert seen == ["x=1+2"]
    finally:
        server.shutdown()
        server.server_close()
    assert _json(b"") == {}
    assert _json(b"not json") == {}
    assert _json(b'"text"') == {}


# --- browser (authorization code with PKCE on a loopback redirect) --------------------------------------------------


def browser_that(kc: FakeKeycloak, reply: dict[str, str] | None = None, *, path: str = "/callback") -> Any:
    """A fake browser: reads the login URL and calls the loopback redirect the way Keycloak would."""

    def open_browser(url: str) -> bool:
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        assert query["code_challenge_method"] == "S256"
        assert query["redirect_uri"].startswith("http://127.0.0.1:")
        kc.challenge = query["code_challenge"]
        answer = reply if reply is not None else {"code": "the-code", "state": query["state"]}
        answer = {k: query["state"] if v == "<state>" else v for k, v in answer.items()}
        target = query["redirect_uri"].replace("/callback", path) + "?" + urllib.parse.urlencode(answer)

        def call() -> None:
            with contextlib.suppress(OSError):
                urllib.request.urlopen(target, timeout=5).read()  # noqa: S310

        threading.Thread(target=call, daemon=True).start()
        return True

    return open_browser


def test_browser_login_catches_the_redirect_and_exchanges_the_code(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)
    urls: list[str] = []
    tokens = login_for(kc, open_browser=browser_that(kc), browser_timeout=10).browser(urls.append)
    assert urls[0].startswith(ENDPOINTS["authorization_endpoint"] + "?")
    assert tokens.refresh_token == "r-1"
    exchange = kc.forms[-1]
    assert exchange["grant_type"] == "authorization_code"
    assert exchange["redirect_uri"].endswith("/callback")


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        ({"code": "the-code", "state": "forged"}, "did not match this login"),
        ({"error": "access_denied", "state": "<state>"}, "access_denied"),
        ({}, "did not match"),
        ({"code": "the-code", "state": "<state>", "iss": "http://127.0.0.1:18080/realms/other"}, "another issuer"),
    ],
)
def test_browser_login_refuses_a_forged_or_failed_redirect(
    idp: FakeIssuer, reply: dict[str, str], message: str
) -> None:
    kc = FakeKeycloak(idp)
    login = login_for(kc, open_browser=browser_that(kc, reply), browser_timeout=10)
    with pytest.raises(LoginError, match=message):
        login.browser(lambda _u: None)


def test_browser_login_answers_404_off_the_callback_and_times_out(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)
    login = login_for(kc, open_browser=browser_that(kc, path="/elsewhere"), browser_timeout=0.5)
    with pytest.raises(LoginError, match="did not come back in time"):
        login.browser(lambda _u: None)


def test_browser_login_reports_a_refused_code(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)

    def wrong_code(url: str) -> bool:
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        return browser_that(kc, {"code": "stolen", "state": query["state"]})(url)  # type: ignore[no-any-return]

    with pytest.raises(LoginError, match="could not be exchanged: invalid_grant"):
        login_for(kc, open_browser=wrong_code, browser_timeout=10).browser(lambda _u: None)


def test_browser_login_reports_a_redirect_with_no_code(idp: FakeIssuer) -> None:
    kc = FakeKeycloak(idp)

    def no_code(url: str) -> bool:
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        return browser_that(kc, {"state": query["state"]})(url)  # type: ignore[no-any-return]

    with pytest.raises(LoginError, match="had no code"):
        login_for(kc, open_browser=no_code, browser_timeout=10).browser(lambda _u: None)


# --- the session: refresh and sign-out ------------------------------------------------------------------------------


def session_for(idp: FakeIssuer, kc: FakeKeycloak, clock: Clock, store: MemoryStore) -> SignIn:
    verifier = JwtVerifier(idp, issuer=ISSUER, audience=AUDIENCE, clients=(CLIENT,))
    return SignIn(login_for(kc, clock), store, verifier, clock=clock)


def test_login_checks_the_token_then_stores_it_and_whoami_reads_it(idp: FakeIssuer) -> None:
    kc, clock, store = FakeKeycloak(idp, "dana", ("/finance/ap",)), Clock(), MemoryStore()
    s = session_for(idp, kc, clock, store)
    who = s.login("device", show_device=lambda _p: None, show_url=lambda _u: None)
    assert who.username == "dana"
    assert store.tokens is not None
    assert s.identity().groups == {"/finance/ap"}


def test_a_token_from_another_realm_is_never_stored(idp: FakeIssuer) -> None:
    kc, store = FakeKeycloak(idp), MemoryStore()
    kc._grant = lambda: Reply(  # type: ignore[method-assign]
        200, {"access_token": idp.token(idp.claims(iss="http://127.0.0.1:1/realms/x")), "token_type": "Bearer"}
    )
    with pytest.raises(AuthError, match="wrong issuer"):
        session_for(idp, kc, Clock(), store).login("device", show_device=lambda _p: None, show_url=lambda _u: None)
    assert store.tokens is None


def test_an_old_access_token_is_refreshed_and_the_new_pair_stored(idp: FakeIssuer) -> None:
    kc, clock, store = FakeKeycloak(idp), Clock(), MemoryStore()
    s = session_for(idp, kc, clock, store)
    s.login("device", show_device=lambda _p: None, show_url=lambda _u: None)
    first = store.tokens
    assert s.access_token() == first.access_token  # type: ignore[union-attr]
    clock.now += 290  # inside the 30-second margin
    fresh = s.access_token()
    assert fresh != first.access_token  # type: ignore[union-attr]
    assert store.tokens is not None
    assert store.tokens.refresh_token == "r-2"
    assert kc.forms[-1]["refresh_token"] == "r-1"


def test_a_refused_refresh_ends_the_session_and_says_how_to_sign_in(idp: FakeIssuer) -> None:
    kc, clock, store = FakeKeycloak(idp), Clock(), MemoryStore()
    s = session_for(idp, kc, clock, store)
    s.login("device", show_device=lambda _p: None, show_url=lambda _u: None)
    kc.refresh_error = "invalid_grant"
    clock.now += 400
    with pytest.raises(SignInRequiredError, match=r"session has ended.*auth login"):
        s.access_token()
    assert store.tokens is None


def test_no_sign_in_or_a_dead_refresh_token_needs_a_new_login(idp: FakeIssuer) -> None:
    kc, clock, store = FakeKeycloak(idp), Clock(), MemoryStore()
    s = session_for(idp, kc, clock, store)
    with pytest.raises(SignInRequiredError, match="not signed in"):
        s.identity()
    store.save(Tokens("a", expires_at=clock.now - 1, refresh_token="r", refresh_expires_at=clock.now - 1))
    with pytest.raises(SignInRequiredError, match="has ended"):
        s.access_token()
    store.save(Tokens("a", expires_at=clock.now - 1))
    with pytest.raises(SignInRequiredError, match="has ended"):
        s.access_token()


def test_logout_revokes_the_session_and_forgets_the_tokens_even_when_keycloak_is_down(idp: FakeIssuer) -> None:
    kc, clock, store = FakeKeycloak(idp), Clock(), MemoryStore()
    s = session_for(idp, kc, clock, store)
    assert s.logout() is False
    s.login("device", show_device=lambda _p: None, show_url=lambda _u: None)
    assert s.logout() is True
    assert kc.revoked == ["r-1"]
    assert store.tokens is None
    store.save(Tokens("a", expires_at=clock.now + 100, refresh_token="r"))
    kc.post = lambda *_a, **_k: Reply(503, {})  # type: ignore[method-assign]
    assert s.logout() is True
    assert store.tokens is None
    store.save(Tokens("a", expires_at=clock.now + 100))
    assert s.logout() is True


# --- the credential store --------------------------------------------------------------------------------------------


class MemoryRing(keyring.backend.KeyringBackend):
    priority = 1

    def __init__(self) -> None:
        super().__init__()  # type: ignore[no-untyped-call]
        self.items: dict[tuple[str, str], str] = {}
        self.broken = False

    def get_password(self, service: str, username: str) -> str | None:
        if self.broken:
            raise keyring.errors.KeyringLocked
        return self.items.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        if self.broken:
            raise keyring.errors.PasswordSetError
        self.items[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        if self.broken:
            raise keyring.errors.KeyringLocked
        if (service, username) not in self.items:
            raise keyring.errors.PasswordDeleteError
        del self.items[(service, username)]


def test_the_keyring_store_round_trips_and_keeps_one_entry_per_issuer_and_client() -> None:
    ring = MemoryRing()
    store = KeyringTokenStore(ISSUER, CLIENT, backend=ring)
    assert store.load() is None
    store.save(Tokens("acc", expires_at=5.0, refresh_token="ref", refresh_expires_at=9.0))
    assert store.load() == Tokens("acc", expires_at=5.0, refresh_token="ref", refresh_expires_at=9.0)
    assert list(ring.items) == [("kgpoc", f"{ISSUER}#{CLIENT}")]
    store.clear()
    store.clear()
    assert ring.items == {}


def test_a_damaged_entry_is_removed_and_store_failures_are_auth_errors() -> None:
    ring = MemoryRing()
    store = KeyringTokenStore(ISSUER, CLIENT, backend=ring)
    ring.items[("kgpoc", f"{ISSUER}#{CLIENT}")] = "{not json"
    assert store.load() is None
    assert ring.items == {}
    ring.items[("kgpoc", f"{ISSUER}#{CLIENT}")] = json.dumps({"access_token": "a", "expires_at": "soon"})
    assert store.load() is None
    ring.broken = True
    for call in (store.load, store.clear, lambda: store.save(Tokens("a", 1.0))):
        with pytest.raises(AuthError, match="credential store"):
            call()


def test_an_insecure_keyring_backend_is_refused() -> None:
    from keyring.backends import fail

    with pytest.raises(AuthError, match="no secure credential store"):
        KeyringTokenStore(ISSUER, CLIENT, backend=fail.Keyring()).load()  # type: ignore[no-untyped-call]


def test_tokens_never_show_in_their_repr_and_bad_stored_forms_read_as_none() -> None:
    t = Tokens("secret-access", 1.0, "secret-refresh")
    assert "secret" not in repr(t)
    assert Tokens.from_json([1]) is None
    assert Tokens.from_json({"access_token": 1}) is None


# --- settings, wiring and the command line ---------------------------------------------------------------------------


def test_sign_in_settings_are_read_and_checked() -> None:
    s = Settings.from_env({"KG_OIDC_ISSUER": "https://idp.example.com/realms/kgpoc/", "KG_OIDC_CLIENT": "c"})
    assert (s.oidc_issuer, s.oidc_client, s.oidc_audience) == ("https://idp.example.com/realms/kgpoc", "c", "kgpoc-api")
    with pytest.raises(ConfigError) as err:
        Settings.from_env({"KG_OIDC_ISSUER": "http://idp.example.com/r", "KG_OIDC_CLIENT": " ", "KG_OIDC_AUDIENCE": ""})
    text = str(err.value)
    assert "KG_OIDC_ISSUER" in text
    assert "KG_OIDC_CLIENT" in text
    assert "KG_OIDC_AUDIENCE" in text


def kit_for(kc: FakeKeycloak, store: MemoryStore) -> SignInKit:
    kit = build_sign_in(Settings(), http=kc, store=store)
    clock = Clock(time.time())
    login = OidcLogin(ISSUER, CLIENT, http=kc, sleep=clock.sleep, clock=clock)
    session = SignIn(login, store, kit.verifier)
    return SignInKit(login=login, verifier=kit.verifier, session=session)


def test_the_auth_commands_log_in_show_the_user_and_log_out(
    idp: FakeIssuer, capsys: pytest.CaptureFixture[str]
) -> None:
    kc, store = FakeKeycloak(idp, "leo", ("/legal",)), MemoryStore()
    kit = kit_for(kc, store)
    settings = Settings()
    assert cli_auth.run_auth(argparse.Namespace(auth_command="login", browser=False), settings, kit) == 0
    out = capsys.readouterr()
    assert "signed in as leo" in out.out
    assert "ABCD-EFGH" in out.err
    assert store.tokens is not None
    assert store.tokens.access_token not in out.out + out.err
    assert cli_auth.run_auth(argparse.Namespace(auth_command="whoami", json=True), settings, kit) == 0
    assert json.loads(capsys.readouterr().out)["groups"] == ["/legal"]
    assert cli_auth.run_auth(argparse.Namespace(auth_command="whoami", json=False), settings, kit) == 0
    assert "groups:  /legal" in capsys.readouterr().out
    assert cli_auth.run_auth(argparse.Namespace(auth_command="logout"), settings, kit) == 0
    assert capsys.readouterr().out.strip() == "signed out"
    assert cli_auth.run_auth(argparse.Namespace(auth_command="logout"), settings, kit) == 0
    assert capsys.readouterr().out.strip() == "not signed in"


def test_the_browser_option_runs_the_browser_flow(idp: FakeIssuer, capsys: pytest.CaptureFixture[str]) -> None:
    kc, store = FakeKeycloak(idp), MemoryStore()
    login = OidcLogin(ISSUER, CLIENT, http=kc, open_browser=browser_that(kc), browser_timeout=10)
    verifier = build_sign_in(Settings(), http=kc, store=store).verifier
    kit = SignInKit(login=login, verifier=verifier, session=SignIn(login, store, verifier))
    assert cli_auth.run_auth(argparse.Namespace(auth_command="login", browser=True), Settings(), kit) == 0
    assert "Opening the login page" in capsys.readouterr().err


def test_whoami_without_a_sign_in_exits_2_with_the_hint(
    monkeypatch: pytest.MonkeyPatch, idp: FakeIssuer, capsys: pytest.CaptureFixture[str]
) -> None:
    kc, store = FakeKeycloak(idp), MemoryStore()
    monkeypatch.setattr(cli_auth, "build_sign_in", lambda settings: build_sign_in(settings, http=kc, store=store))
    assert main(["auth", "whoami"]) == 2
    assert "not signed in; sign in with ./run.sh auth login" in capsys.readouterr().err


def test_an_issuer_that_sends_iss_must_send_its_own(idp: FakeIssuer) -> None:
    # RFC 9207 (mix-up defense): when discovery says iss is sent, a redirect without it is refused
    kc = FakeKeycloak(idp)
    kc.discovery["authorization_response_iss_parameter_supported"] = True
    login = login_for(kc, open_browser=browser_that(kc), browser_timeout=10)
    with pytest.raises(LoginError, match="another issuer"):
        login.browser(lambda _u: None)
    kc = FakeKeycloak(idp)
    kc.discovery["authorization_response_iss_parameter_supported"] = True
    good = {"code": "the-code", "state": "<state>", "iss": ISSUER}
    tokens = login_for(kc, open_browser=browser_that(kc, good), browser_timeout=10).browser(lambda _u: None)
    assert tokens.refresh_token == "r-1"
