"""Access tokens are checked locally: every forged, misdirected, stale or wrong-kind token is refused with a reason."""

from __future__ import annotations

import json
import time
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from kg_poc.adapters.auth.jwks import HttpSigningKeys, check_url
from kg_poc.auth.model import REASONS, AuthError, Identity, TokenRejectedError
from kg_poc.auth.verify import MAX_TOKEN_CHARS, JwtVerifier
from tests.tokens import AUDIENCE, CLIENT, ISSUER, FakeIssuer


@pytest.fixture(scope="module")
def idp() -> FakeIssuer:
    return FakeIssuer()


def verifier(keys: Any, **kw: Any) -> JwtVerifier:
    return JwtVerifier(keys, issuer=ISSUER, audience=AUDIENCE, clients=(CLIENT,), **kw)


def rejected(v: JwtVerifier, token: str) -> str:
    with pytest.raises(TokenRejectedError) as err:
        v.verify(token)
    assert err.value.reason in REASONS
    assert len(token) < 8 or token not in str(err.value)  # a refusal never echoes the token
    return err.value.reason


def test_a_valid_token_gives_the_user_and_the_group_paths(idp: FakeIssuer) -> None:
    who = verifier(idp).verify(idp.token(idp.claims("dana", ("/finance/ap", "/legal"))))
    assert isinstance(who, Identity)
    assert (who.username, who.subject, who.client, who.issuer) == ("dana", "id-dana", CLIENT, ISSUER)
    assert who.groups == {"/finance/ap", "/legal"}
    assert who.session == "s-1"
    assert who.token_id == "j-1"
    assert who.expires_at > time.time()


def test_an_ec_signed_token_is_accepted_when_the_key_set_has_the_ec_key(idp: FakeIssuer) -> None:
    assert verifier(idp).verify(idp.token(kid="e1", alg="ES256")).username == "santosh"


def test_a_token_signed_by_another_key_is_refused_as_a_bad_signature(idp: FakeIssuer) -> None:
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert rejected(verifier(idp), idp.token(key=other)) == "bad signature"


def test_a_token_with_a_changed_payload_is_refused(idp: FakeIssuer) -> None:
    header, _, sig = idp.token().split(".")
    forged_body = idp.token(idp.claims("santosh", ("/legal",))).split(".")[1]
    assert rejected(verifier(idp), f"{header}.{forged_body}.{sig}") == "bad signature"


def test_alg_none_is_refused(idp: FakeIssuer) -> None:
    assert rejected(verifier(idp), idp.unsigned()) == "algorithm not allowed"


def test_hmac_signed_with_the_public_key_is_refused(idp: FakeIssuer) -> None:
    assert rejected(verifier(idp), idp.hmac_with_public_key()) == "algorithm not allowed"


def test_an_algorithm_that_does_not_match_the_key_is_refused(idp: FakeIssuer) -> None:
    assert rejected(verifier(idp), idp.token(kid="k1", alg="ES256")) == "algorithm not allowed"


def test_an_unknown_or_missing_key_id_is_refused(idp: FakeIssuer) -> None:
    assert rejected(verifier(idp), idp.token(kid="rotated-away")) == "unknown signing key"
    import jwt

    no_kid = jwt.encode(idp.claims(), idp.rsa, algorithm="RS256")
    assert rejected(verifier(idp), no_kid) == "unknown signing key"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"iss": "http://127.0.0.1:18080/realms/other"}, "wrong issuer"),
        ({"aud": "account"}, "wrong audience"),
        ({"aud": None}, "missing claim"),
        ({"exp": int(time.time()) - 3600}, "expired"),
        ({"nbf": int(time.time()) + 3600}, "not yet valid"),
        ({"iat": int(time.time()) + 3600}, "issued in the future"),
        ({"typ": "ID"}, "wrong token type"),
        ({"typ": "Refresh"}, "wrong token type"),
        ({"azp": "some-other-client"}, "wrong client"),
        ({"preferred_username": None}, "missing claim"),
        ({"preferred_username": "  "}, "missing claim"),
        ({"sub": None}, "missing claim"),
        ({"sub": ""}, "missing claim"),
        ({"groups": "/procurement"}, "malformed"),
        ({"exp": "soon"}, "malformed"),
    ],
)
def test_claims_that_fail_a_check_are_refused(idp: FakeIssuer, change: dict[str, Any], reason: str) -> None:
    claims = {**idp.claims(), **change}
    assert rejected(verifier(idp), idp.token({k: v for k, v in claims.items() if v is not None})) == reason


def test_clock_skew_is_allowed_up_to_the_leeway_and_no_further(idp: FakeIssuer) -> None:
    token = idp.token()
    exp = json.loads(__import__("base64").urlsafe_b64decode(token.split(".")[1] + "==").decode())["exp"]
    assert verifier(idp, leeway=30, clock=lambda: exp + 29).verify(token).username == "santosh"
    assert rejected(verifier(idp, leeway=30, clock=lambda: exp + 31), token) == "expired"
    assert rejected(verifier(idp, leeway=0, clock=lambda: exp + 1), token) == "expired"


@pytest.mark.parametrize("token", ["", "abc", "a.b", "a.b.c", "x" * (MAX_TOKEN_CHARS + 1)])
def test_garbage_is_refused_as_malformed(idp: FakeIssuer, token: str) -> None:
    assert rejected(verifier(idp), token) == "malformed"


def test_any_client_is_allowed_when_none_is_named(idp: FakeIssuer) -> None:
    v = JwtVerifier(idp, issuer=ISSUER, audience=AUDIENCE)
    assert v.verify(idp.token(idp.claims(azp="kgpoc-api-tests"))).client == "kgpoc-api-tests"


def test_the_verifier_refuses_unsafe_settings(idp: FakeIssuer) -> None:
    for algs in (["none"], ["RS256", "HS256"]):
        with pytest.raises(ValueError, match="never accepted"):
            JwtVerifier(idp, issuer=ISSUER, audience=AUDIENCE, algorithms=algs)
    with pytest.raises(ValueError, match="issuer"):
        JwtVerifier(idp, issuer="", audience=AUDIENCE)
    with pytest.raises(ValueError, match="leeway"):
        JwtVerifier(idp, issuer=ISSUER, audience=AUDIENCE, leeway=-1)


def test_a_refusal_message_names_the_reason() -> None:
    assert str(TokenRejectedError("expired")) == "token rejected: expired"
    assert str(TokenRejectedError("wrong client", "x")) == "token rejected: wrong client (x)"


# --- the key set cache -----------------------------------------------------------------------------------------------


class Server:
    def __init__(self, idp: FakeIssuer) -> None:
        self.idp, self.calls, self.down, self.body = idp, 0, False, b""

    def __call__(self, _url: str, _timeout: float) -> bytes:
        self.calls += 1
        if self.down:
            raise OSError("connection refused")
        return self.body or json.dumps(self.idp.jwks()).encode()


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def keyset(server: Server, clock: Clock) -> HttpSigningKeys:
    url = f"{ISSUER}/protocol/openid-connect/certs"
    return HttpSigningKeys(url, ttl=300, min_refresh=30, fetch=server, clock=clock)


def test_keys_are_fetched_once_and_cached_until_stale() -> None:
    server, clock = Server(FakeIssuer()), Clock()
    keys = keyset(server, clock)
    assert keys.key_for("k1") is not None
    assert keys.key_for("k1") is not None
    assert server.calls == 1
    clock.now += 301
    assert keys.key_for("k1") is not None
    assert server.calls == 2


def test_a_rotated_key_is_picked_up_and_unknown_ids_cannot_flood_the_provider() -> None:
    idp = FakeIssuer()
    server, clock = Server(idp), Clock()
    keys, v = keyset(server, clock), None
    v = verifier(keys)
    assert v.verify(idp.token()).username == "santosh"
    new = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    idp.add_rsa("k2", new)
    del idp.keys["k1"]
    rotated = idp.token(kid="k2", key=new)
    assert rejected(v, rotated) == "unknown signing key"  # refreshed too recently: no second fetch yet
    assert server.calls == 1
    for _ in range(50):
        keys.key_for("made-up")
    assert server.calls == 1
    clock.now += 31
    assert v.verify(rotated).username == "santosh"
    assert server.calls == 2
    assert rejected(v, idp.token()) == "unknown signing key"  # the retired key is gone


def test_an_unreachable_provider_keeps_fresh_keys_and_fails_closed_without_any() -> None:
    server, clock = Server(FakeIssuer()), Clock()
    keys = keyset(server, clock)
    assert keys.key_for("k1") is not None
    server.down = True
    clock.now += 31
    assert keys.key_for("unknown") is None
    assert keys.key_for("k1") is not None
    clock.now += 300
    with pytest.raises(AuthError, match="could not read the signing keys"):
        keys.key_for("k1")
    cold = keyset(server, Clock())
    with pytest.raises(AuthError):
        cold.key_for("k1")


def test_a_key_set_that_is_not_a_key_set_is_an_error_and_encryption_keys_are_ignored() -> None:
    server = Server(FakeIssuer())
    server.body = b'{"nope": 1}'
    with pytest.raises(AuthError, match="did not return a JSON Web Key Set"):
        keyset(server, Clock()).key_for("k1")
    mixed = [{"kid": "enc", "use": "enc", "kty": "RSA"}, {"kid": "k1", "kty": "RSA"}]
    server.body = json.dumps({"keys": mixed}).encode()
    keys = keyset(server, Clock())
    assert keys.key_for("enc") is None
    assert keys.key_for("k1") is not None


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://idp.example.com/certs", True),
        ("http://127.0.0.1:18080/certs", True),
        ("http://localhost:18080/certs", True),
        ("http://idp.example.com/certs", False),
        ("file:///etc/passwd", False),
        ("https:///nohost", False),
    ],
)
def test_only_https_or_loopback_http_is_used(url: str, ok: bool) -> None:
    if ok:
        assert check_url(url, "x") == url
    else:
        with pytest.raises(ValueError, match="https"):
            check_url(url, "x")


def test_http_fetch_reads_a_local_server_and_refuses_an_oversized_body() -> None:
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from kg_poc.adapters.auth import jwks

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = b'{"keys": []}' if self.path == "/ok" else b"x" * (jwks.MAX_JWKS_BYTES + 10)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        assert jwks.http_fetch(f"{base}/ok", 5) == b'{"keys": []}'
        with pytest.raises(ValueError, match="too large"):
            jwks.http_fetch(f"{base}/big", 5)
    finally:
        server.shutdown()
        server.server_close()
