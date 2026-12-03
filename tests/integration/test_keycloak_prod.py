"""The auth-prod profile for real: Keycloak in production mode on PostgreSQL, in a throwaway compose project.

``./run.sh integration`` starts a copy of the profile under ``<project>-authprodtest`` on ``KEYCLOAK_PROD_TEST_PORT``
with random secrets and removes it, volumes included, after the run. The demo project's containers are not touched.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

from kg_poc.adapters.auth.http import UrllibHttp
from kg_poc.adapters.auth.jwks import HttpSigningKeys
from kg_poc.adapters.auth.keycloak_admin import KeycloakMembership
from kg_poc.adapters.auth.oidc import OidcLogin
from kg_poc.auth.verify import JwtVerifier
from tests.integration.keycloak_fixture import ThrowawayKeycloak

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def prod() -> ThrowawayKeycloak:
    base = os.environ.get("KEYCLOAK_PROD_TEST_URL")
    admin = os.environ.get("KEYCLOAK_PROD_TEST_ADMIN_PASSWORD")
    sync = os.environ.get("KEYCLOAK_PROD_TEST_SYNC_SECRET")
    if not (base and admin and sync):
        pytest.fail("the throwaway auth-prod Keycloak is not configured; run ./run.sh integration (it starts it)")
    kc = ThrowawayKeycloak(base, admin, sync)
    kc.prepare()
    return kc


def _verifier(kc: ThrowawayKeycloak) -> JwtVerifier:
    login = OidcLogin(kc.issuer, "kgpoc-cli")
    return JwtVerifier(HttpSigningKeys(lambda: login.endpoint("jwks_uri")), issuer=kc.issuer, audience="kgpoc-api")


def test_production_mode_publishes_the_realm_on_the_configured_hostname(prod: ThrowawayKeycloak) -> None:
    reply = UrllibHttp(timeout=15).get(f"{prod.issuer}/.well-known/openid-configuration")
    assert reply.status == 200
    assert reply.body["issuer"] == prod.issuer
    assert reply.body["device_authorization_endpoint"].startswith(prod.issuer)
    assert "S256" in reply.body["code_challenge_methods_supported"]


def test_a_real_token_from_production_mode_passes_every_check(prod: ThrowawayKeycloak) -> None:
    token = prod.password_token("santosh")["access_token"]
    who = _verifier(prod).verify(token)
    assert (who.username, who.groups, who.issuer) == ("santosh", frozenset({"/procurement"}), prod.issuer)


def test_the_sync_account_reads_live_membership_from_production_mode(prod: ThrowawayKeycloak) -> None:
    who = _verifier(prod).verify(prod.password_token("ravi")["access_token"])
    live = KeycloakMembership(prod.issuer, "kgpoc-sync", prod.sync_secret).membership(who)
    assert (live.enabled, live.groups, live.mode) == (True, frozenset({"/risk"}), "live")
    prod.set_member("ravi", "/risk", member=False)
    try:
        assert KeycloakMembership(prod.issuer, "kgpoc-sync", prod.sync_secret).membership(who).groups == frozenset()
    finally:
        prod.set_member("ravi", "/risk", member=True)


def test_production_mode_runs_on_its_own_postgres_with_no_published_database_port() -> None:
    project = os.environ.get("KEYCLOAK_PROD_TEST_PROJECT", "")
    docker = shutil.which("docker")
    assert project.endswith("-authprodtest"), "the test server must be the throwaway project, never the demo one"
    assert docker
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [docker, "compose", "-p", project, "--profile", "auth-prod", "ps", "--format", "json"],
        capture_output=True,
        text=True,
        check=True,
    )
    rows = [json.loads(line) for line in done.stdout.splitlines() if line.strip()]
    services = {r["Service"]: r for r in rows}
    assert {"keycloak-prod", "keycloak-db"} <= services.keys(), services.keys()
    assert services["keycloak-db"]["Health"] == "healthy"
    assert not services["keycloak-db"].get("Publishers") or all(
        not p.get("PublishedPort") for p in services["keycloak-db"]["Publishers"]
    )
    inspect = subprocess.run(  # noqa: S603 - fixed arguments
        [docker, "inspect", services["keycloak-prod"]["Name"], "--format", "{{json .Config.Cmd}}|{{json .Config.Env}}"],
        capture_output=True,
        text=True,
        check=True,
    )
    command, env = inspect.stdout.strip().split("|", 1)
    assert json.loads(command)[:1] == ["start"], command
    names = {e.split("=", 1)[0]: e.split("=", 1)[1] for e in json.loads(env)}
    assert (names["KC_DB"], names["KC_DB_URL_HOST"], names["KC_HOSTNAME_STRICT"]) == ("postgres", "keycloak-db", "true")
