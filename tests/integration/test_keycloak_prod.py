"""The auth-prod profile for real: Keycloak in production mode on PostgreSQL, in a throwaway compose project.

``./run.sh integration`` starts a copy of the profile under ``<project>-authprodtest`` on ``KEYCLOAK_PROD_TEST_PORT``
with random secrets and a throwaway local CA, and removes it, volumes and certificate included, after the run. The demo
project's containers are not touched. The server answers HTTPS only; the app's clients trust the CA through
``KG_OIDC_CA_FILE`` and nothing else.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request

import pytest

from kg_poc.adapters.auth.http import UrllibHttp
from kg_poc.adapters.auth.keycloak_admin import KeycloakMembership
from kg_poc.auth.verify import JwtVerifier
from kg_poc.config import Settings
from kg_poc.wiring.auth import build_api_verifier, issuer_http
from tests.integration.keycloak_fixture import ThrowawayKeycloak

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def prod() -> ThrowawayKeycloak:
    base = os.environ.get("KEYCLOAK_PROD_TEST_URL")
    admin = os.environ.get("KEYCLOAK_PROD_TEST_ADMIN_PASSWORD")
    sync = os.environ.get("KEYCLOAK_PROD_TEST_SYNC_SECRET")
    ca = os.environ.get("KEYCLOAK_PROD_TEST_CA")
    if not (base and admin and sync and ca):
        pytest.fail("the throwaway auth-prod Keycloak is not configured; run ./run.sh integration (it starts it)")
    kc = ThrowawayKeycloak(base, admin, sync, ca_file=ca)
    kc.prepare()
    return kc


def _settings(kc: ThrowawayKeycloak) -> Settings:
    """The app's settings for this server: the https issuer and the CA bundle, as auth-prod sets them."""
    return Settings(oidc_issuer=kc.issuer, oidc_ca_file=kc.ca_file or "", sync_secret=kc.sync_secret)


def _verifier(kc: ThrowawayKeycloak) -> JwtVerifier:
    return build_api_verifier(_settings(kc))


def test_production_mode_publishes_the_realm_over_https_on_the_configured_hostname(prod: ThrowawayKeycloak) -> None:
    assert prod.issuer.startswith("https://127.0.0.1:")
    assert not [p for p in _settings(prod).problems() if "KG_OIDC" in p]
    reply = issuer_http(_settings(prod)).get(f"{prod.issuer}/.well-known/openid-configuration")
    assert reply.status == 200
    assert reply.body["issuer"] == prod.issuer
    assert reply.body["device_authorization_endpoint"].startswith(prod.issuer)
    assert reply.body["jwks_uri"].startswith("https://")
    assert "S256" in reply.body["code_challenge_methods_supported"]


def test_the_issuer_certificate_is_checked_against_the_ca_bundle(prod: ThrowawayKeycloak) -> None:
    """Without the CA the system trust store refuses the server: the bundle is what makes the issuer trusted."""
    with pytest.raises(urllib.error.URLError, match="CERTIFICATE_VERIFY_FAILED"):
        UrllibHttp(timeout=15).get(f"{prod.issuer}/.well-known/openid-configuration")


def test_production_mode_does_not_answer_plain_http(prod: ThrowawayKeycloak) -> None:
    plain = prod.base.replace("https://", "http://", 1)
    with pytest.raises((urllib.error.URLError, ConnectionError)):
        urllib.request.urlopen(f"{plain}/realms/kgpoc", timeout=15).read()  # noqa: S310 - the loopback test server


def test_a_real_token_from_production_mode_passes_every_check(prod: ThrowawayKeycloak) -> None:
    token = prod.password_token("santosh")["access_token"]
    who = _verifier(prod).verify(token)
    assert (who.username, who.groups, who.issuer) == ("santosh", frozenset({"/procurement"}), prod.issuer)


def test_the_sync_account_reads_live_membership_from_production_mode(prod: ThrowawayKeycloak) -> None:
    who = _verifier(prod).verify(prod.password_token("ravi")["access_token"])
    source = KeycloakMembership(prod.issuer, "kgpoc-sync", prod.sync_secret, http=issuer_http(_settings(prod)))
    live = source.membership(who)
    assert (live.enabled, live.groups, live.mode) == (True, frozenset({"/risk"}), "live")
    prod.set_member("ravi", "/risk", member=False)
    try:
        assert source.membership(who).groups == frozenset()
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
    assert (names["KC_HTTP_ENABLED"], names["KC_HOSTNAME"][:8]) == ("false", "https://")
