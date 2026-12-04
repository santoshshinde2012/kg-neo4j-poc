"""Test-only access to the throwaway Keycloak of ``./run.sh integration`` (compose project ``*-authtest``).

Nothing here exists in the realm file or any production setting. The tests sign in as the bootstrap administrator of
the throwaway server, give the demo users fresh random passwords, and create a public client ``kgpoc-tests`` with the
password grant so that a test can get a real token without a browser. The server is deleted after the run.
"""

from __future__ import annotations

import os
import secrets
import ssl
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

import pytest

from kg_poc.adapters.auth.http import Reply, UrllibHttp

REALM = "kgpoc"
TEST_CLIENT = "kgpoc-tests"


@dataclass
class ThrowawayKeycloak:
    """The throwaway server, its administrator token, and the per-run user passwords (kept in memory)."""

    base: str
    admin_password: str = field(repr=False)
    sync_secret: str = field(repr=False)
    passwords: dict[str, str] = field(default_factory=dict, repr=False)
    ca_file: str | None = None  # the local CA of an https server (the auth-prod copy)
    http: UrllibHttp = field(init=False)

    def __post_init__(self) -> None:
        self.http = UrllibHttp(timeout=15, ca_file=self.ca_file)

    @property
    def issuer(self) -> str:
        return f"{self.base}/realms/{REALM}"

    @property
    def admin(self) -> str:
        return f"{self.base}/admin/realms/{REALM}"

    def _admin_token(self) -> str:
        form = {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": os.environ.get("KEYCLOAK_ADMIN_USER", "kgpoc-admin"),
            "password": self.admin_password,
        }
        reply = self.http.post(f"{self.base}/realms/master/protocol/openid-connect/token", form)
        assert reply.status == 200, f"the test administrator could not sign in: {reply.body.get('error')}"
        return str(reply.body["access_token"])

    def call(self, method: str, path: str, body: Any = None) -> Reply:
        """An admin API call as the bootstrap administrator."""
        import json
        import urllib.error
        import urllib.request

        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(  # noqa: S310 - the loopback test server
            f"{self.admin}{path}",
            data=data,
            method=method,
            headers={"Authorization": f"Bearer {self._admin_token()}", "Content-Type": "application/json"},
        )
        try:
            context = ssl.create_default_context(cafile=self.ca_file) if self.ca_file else None
            with urllib.request.urlopen(request, timeout=15, context=context) as response:  # noqa: S310
                raw = response.read().strip()
                parsed = json.loads(raw) if raw else {}
                return Reply(response.status, parsed if isinstance(parsed, dict) else {"items": parsed})
        except urllib.error.HTTPError as err:
            return Reply(err.code, {})

    def user_id(self, username: str) -> str:
        reply = self.call("GET", f"/users?username={urllib.parse.quote(username)}&exact=true")
        return str(reply.body["items"][0]["id"])

    def group_id(self, path: str) -> str:
        reply = self.call("GET", f"/group-by-path/{path.lstrip('/')}")
        return str(reply.body["id"])

    def set_member(self, username: str, path: str, *, member: bool) -> None:
        method = "PUT" if member else "DELETE"
        reply = self.call(method, f"/users/{self.user_id(username)}/groups/{self.group_id(path)}")
        assert reply.status == 204, reply

    def set_enabled(self, username: str, *, enabled: bool) -> None:
        uid = self.user_id(username)
        reply = self.call("PUT", f"/users/{uid}", {"enabled": enabled})
        assert reply.status == 204, reply

    def prepare(self) -> None:
        """Random passwords for the demo users and the test-only password-grant client."""
        for user in ("santosh", "leo", "ravi", "dana"):
            password = secrets.token_urlsafe(24)
            reply = self.call(
                "PUT",
                f"/users/{self.user_id(user)}/reset-password",
                {"type": "password", "value": password, "temporary": False},
            )
            assert reply.status == 204, reply
            self.passwords[user] = password
        if not self.call("GET", f"/clients?clientId={TEST_CLIENT}").body.get("items"):
            mappers = [
                {
                    "name": "groups",
                    "protocol": "openid-connect",
                    "protocolMapper": "oidc-group-membership-mapper",
                    "config": {"claim.name": "groups", "full.path": "true", "access.token.claim": "true"},
                },
                {
                    "name": "audience",
                    "protocol": "openid-connect",
                    "protocolMapper": "oidc-audience-mapper",
                    "config": {"included.custom.audience": "kgpoc-api", "access.token.claim": "true"},
                },
            ]
            client = {
                "clientId": TEST_CLIENT,
                "publicClient": True,
                "directAccessGrantsEnabled": True,
                "standardFlowEnabled": False,
                "protocolMappers": mappers,
            }
            assert self.call("POST", "/clients", client).status == 201

    def password_token(self, user: str, client: str = TEST_CLIENT) -> dict[str, Any]:
        """A real token for a user through the test-only client."""
        form = {"grant_type": "password", "client_id": client, "username": user, "password": self.passwords[user]}
        form["scope"] = "openid"
        reply = self.http.post(f"{self.issuer}/protocol/openid-connect/token", form)
        assert reply.status == 200, reply.body.get("error")
        return reply.body


@pytest.fixture(scope="session")
def keycloak() -> ThrowawayKeycloak:
    base = os.environ.get("KEYCLOAK_TEST_URL")
    admin = os.environ.get("KEYCLOAK_TEST_ADMIN_PASSWORD")
    sync = os.environ.get("KEYCLOAK_TEST_SYNC_SECRET")
    if not (base and admin and sync):
        pytest.fail("the throwaway Keycloak is not configured; run ./run.sh integration (it starts keycloak-test)")
    kc = ThrowawayKeycloak(base, admin, sync)
    kc.prepare()
    return kc
