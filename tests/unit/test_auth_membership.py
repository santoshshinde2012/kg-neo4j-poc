"""Group changes: by token expiry (default), or live from Keycloak with a short cache, failing closed."""

# ruff: noqa: ARG002 - the fake keeps the signature of the port it stands in for

from __future__ import annotations

from collections.abc import Mapping

import pytest

from kg_poc.adapters.auth.http import Reply
from kg_poc.adapters.auth.keycloak_admin import KeycloakMembership, admin_base
from kg_poc.auth.membership import CachedMembership, Membership, TokenMembership, current_membership
from kg_poc.auth.model import AuthError, Identity, SignInRequiredError
from kg_poc.auth.principals import PrincipalMap
from kg_poc.auth.resolve import current_requester
from kg_poc.config import ConfigError, Settings
from kg_poc.wiring import auth as wiring_auth
from tests.tokens import ISSUER

SANTOSH = Identity(subject="u-santosh", username="santosh", groups=frozenset({"/procurement"}))
BASE = "http://127.0.0.1:18080/admin/realms/kgpoc"


class FakeAdmin:
    def __init__(self) -> None:
        self.groups: dict[str, list[str]] = {"u-santosh": ["/procurement"]}
        self.enabled = {"u-santosh": True}
        self.token_calls = 0
        self.reads = 0
        self.status = 200
        self.token_status = 200
        self.down = False
        self.auth_headers: list[str] = []

    def post(self, url: str, form: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Reply:
        assert url == f"{ISSUER}/protocol/openid-connect/token"
        assert form["grant_type"] == "client_credentials"
        self.token_calls += 1
        if self.down:
            raise ConnectionRefusedError
        if self.token_status != 200:
            return Reply(self.token_status, {"error": "unauthorized_client"})
        return Reply(200, {"access_token": f"svc-{self.token_calls}", "expires_in": 300})

    def get(self, url: str, *, headers: Mapping[str, str] | None = None) -> Reply:
        if self.down:
            raise TimeoutError
        self.reads += 1
        self.auth_headers.append((headers or {}).get("Authorization", ""))
        if self.status != 200:
            return Reply(self.status, {})
        user = url.removeprefix(f"{BASE}/users/").split("/")[0].split("?")[0]
        if user not in self.enabled:
            return Reply(404, {"error": "User not found"})
        if url.endswith(user):
            return Reply(200, {"id": user, "enabled": self.enabled[user]})
        return Reply(200, {"items": [{"id": p, "name": p, "path": p} for p in self.groups[user]]})


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def live(admin: FakeAdmin, clock: Clock | None = None) -> KeycloakMembership:
    return KeycloakMembership(ISSUER, "kgpoc-sync", "s" * 32, http=admin, clock=clock or Clock())


def test_token_mode_uses_the_groups_in_the_token() -> None:
    assert TokenMembership().membership(SANTOSH) == Membership(True, frozenset({"/procurement"}))


def test_live_mode_reads_the_current_groups_and_reuses_the_service_token() -> None:
    admin, clock = FakeAdmin(), Clock()
    source = live(admin, clock)
    assert source.membership(SANTOSH).groups == {"/procurement"}
    admin.groups["u-santosh"] = []  # removed from the group in Keycloak
    assert source.membership(SANTOSH).groups == frozenset()
    assert admin.token_calls == 1
    assert set(admin.auth_headers) == {"Bearer svc-1"}
    clock.now += 280  # within 30 seconds of the service token's expiry
    source.membership(SANTOSH)
    assert admin.token_calls == 2


def test_a_removed_or_disabled_user_has_no_groups_and_is_refused() -> None:
    admin = FakeAdmin()
    source = live(admin)
    admin.enabled["u-santosh"] = False
    with pytest.raises(SignInRequiredError, match="disabled"):
        current_membership(SANTOSH, source)
    ghost = Identity(subject="u-gone", username="gone")
    assert source.membership(ghost) == Membership(False, frozenset(), mode="live")


def test_a_failed_live_read_refuses_the_question() -> None:
    admin = FakeAdmin()
    admin.status = 403
    with pytest.raises(AuthError, match="HTTP 403"):
        live(admin).membership(SANTOSH)
    admin.status = 401
    source = live(admin)
    with pytest.raises(AuthError, match="HTTP 401"):
        source.membership(SANTOSH)
    admin.status = 200
    source.membership(SANTOSH)
    assert admin.token_calls == 3  # a 401 drops the cached service token
    admin.down = True
    with pytest.raises(AuthError, match="did not answer"):
        live(admin).membership(SANTOSH)
    with pytest.raises(AuthError, match="did not answer"):
        source.membership(SANTOSH)


def test_a_refused_sync_account_says_to_check_its_secret() -> None:
    admin = FakeAdmin()
    admin.token_status = 401
    with pytest.raises(AuthError, match="check KG_SYNC_CLIENT_SECRET"):
        live(admin).membership(SANTOSH)


def test_the_cache_keeps_a_membership_for_its_ttl_only() -> None:
    admin, clock = FakeAdmin(), Clock()
    cached = CachedMembership(live(admin), ttl=30, clock=clock)
    cached.membership(SANTOSH)
    admin.groups["u-santosh"] = ["/legal"]
    assert cached.membership(SANTOSH).groups == {"/procurement"}
    clock.now += 31
    assert cached.membership(SANTOSH).groups == {"/legal"}
    assert admin.reads == 4


def test_the_admin_base_comes_from_the_issuer() -> None:
    assert admin_base("https://idp.example.com/auth/realms/kgpoc/") == "https://idp.example.com/auth/admin/realms/kgpoc"
    for bad in ("https://idp.example.com/kgpoc", "https://idp.example.com/realms/"):
        with pytest.raises(ValueError, match="not a Keycloak realm issuer"):
            admin_base(bad)


def test_settings_for_live_membership() -> None:
    s = Settings.from_env({"KG_MEMBERSHIP": "live", "KG_SYNC_CLIENT_SECRET": "x" * 20, "KG_MEMBERSHIP_TTL": "10"})
    assert (s.membership, s.membership_ttl, s.sync_client) == ("live", 10.0, "kgpoc-sync")
    assert "x" * 20 not in repr(s)
    with pytest.raises(ConfigError, match="KG_MEMBERSHIP=live needs KG_SYNC_CLIENT_SECRET"):
        Settings.from_env({"KG_MEMBERSHIP": "live"})
    with pytest.raises(ConfigError, match="KG_MEMBERSHIP_TTL"):
        Settings.from_env({"KG_MEMBERSHIP_TTL": "-1"})
    assert isinstance(wiring_auth.membership_source(Settings()), TokenMembership)
    assert isinstance(wiring_auth.membership_source(s), CachedMembership)


def test_the_signed_in_requester_uses_the_live_groups() -> None:
    class Session:
        def identity(self) -> Identity:
            return SANTOSH

    class Kit:
        session = Session()

    admin = FakeAdmin()
    admin.groups["u-santosh"] = ["/legal"]
    r = wiring_auth.signed_in_requester(Settings(), Kit(), live(admin))  # type: ignore[arg-type]
    assert r.groups == frozenset({"legal"})


def test_the_current_requester_uses_the_live_groups_and_refuses_a_disabled_account() -> None:
    admin = FakeAdmin()
    source = live(admin)
    who = current_requester(SANTOSH, source, PrincipalMap())
    assert (who.user, who.groups, who.membership, who.basis) == ("santosh", frozenset({"procurement"}), "live", "token")
    admin.groups["u-santosh"] = []
    assert current_requester(SANTOSH, source, PrincipalMap()).groups == frozenset()
    admin.enabled["u-santosh"] = False
    with pytest.raises(SignInRequiredError, match="disabled"):
        current_requester(SANTOSH, source, PrincipalMap())
