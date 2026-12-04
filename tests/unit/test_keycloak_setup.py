"""The Keycloak services in docker-compose.yml and the realm file follow the rules in docs/sign-in.md."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
REALM: dict[str, Any] = json.loads((ROOT / "deploy" / "keycloak" / "kgpoc-realm.json").read_text(encoding="utf-8"))


def _client(client_id: str) -> dict[str, Any]:
    return next(c for c in REALM["clients"] if c["clientId"] == client_id)


def _service(name: str) -> str:
    match = re.search(rf"^  {name}:\n(.*?)(?=^  [a-z][\w-]*:\n|^volumes:)", COMPOSE, re.M | re.S)
    assert match, f"{name} is not a service in docker-compose.yml"
    return match.group(1)


def test_every_image_is_pinned_by_version_and_digest() -> None:
    images = re.findall(r"^\s+image: (\S+)", COMPOSE, re.M)
    assert len(images) == 4  # neo4j, keycloak, postgres, jaeger
    for image in images:
        assert re.fullmatch(r"[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}", image), image


def test_keycloak_services_use_profiles_loopback_ports_and_health_checks() -> None:
    for name, profile in (
        ("keycloak-dev", "auth-dev"),
        ("keycloak-prod", "auth-prod"),
        ("keycloak-db", "auth-prod"),
        ("keycloak-test", "auth-test"),
    ):
        body = _service(name)
        assert f'profiles: ["{profile}"]' in body, name
        for port in re.findall(r'- "([^"]+)"', body):
            if ":" in port and port[0].isdigit():
                assert port.startswith("127.0.0.1:"), (name, port)
    assert "/health/ready" in COMPOSE
    assert "pg_isready" in _service("keycloak-db")
    assert "condition: service_healthy" in _service("keycloak-prod")
    assert "KC_DB: postgres" in _service("keycloak-prod")
    assert "KC_DB: dev-mem" in _service("keycloak-test")


def test_no_secret_is_written_in_the_compose_file_or_the_realm() -> None:
    keycloak = COMPOSE.split("x-keycloak:", 1)[1].split("\nservices:", 1)[0]
    keycloak += "".join(_service(n) for n in ("keycloak-dev", "keycloak-prod", "keycloak-db", "keycloak-test"))
    checked = 0
    for line in keycloak.splitlines():
        if re.search(r"(PASSWORD|SECRET):", line):
            checked += 1
            assert re.search(r":\s*\$\{[A-Z_]+:-\}\s*$", line), line
    assert checked >= 4
    assert _client("kgpoc-sync")["secret"] == "${KG_SYNC_CLIENT_SECRET}"


def test_the_cli_client_is_public_with_device_code_and_pkce_and_no_password_grant() -> None:
    cli = _client("kgpoc-cli")
    assert cli["publicClient"] is True
    assert cli["attributes"]["pkce.code.challenge.method"] == "S256"
    assert cli["attributes"]["oauth2.device.authorization.grant.enabled"] == "true"
    assert cli["redirectUris"] == ["http://127.0.0.1/*"]
    assert all(c.get("directAccessGrantsEnabled") is False for c in REALM["clients"])
    assert all(c.get("implicitFlowEnabled") is False for c in REALM["clients"])


def test_tokens_carry_full_group_paths_and_the_api_audience() -> None:
    mappers = {m["protocolMapper"]: m["config"] for m in _client("kgpoc-cli")["protocolMappers"]}
    groups = mappers["oidc-group-membership-mapper"]
    assert groups["claim.name"] == "groups"
    assert groups["full.path"] == "true"
    assert groups["access.token.claim"] == "true"
    assert mappers["oidc-audience-mapper"]["included.custom.audience"] == "kgpoc-api"


def test_the_sync_service_account_has_only_view_users() -> None:
    sync = _client("kgpoc-sync")
    assert sync["serviceAccountsEnabled"] is True
    assert sync["fullScopeAllowed"] is False
    assert "kc-admin-api" in sync["defaultClientScopes"]
    account = next(u for u in REALM["users"] if u.get("serviceAccountClientId") == "kgpoc-sync")
    assert account["clientRoles"] == {"realm-management": ["view-users"]}
    assert "realmRoles" not in account


def test_the_demo_users_have_the_groups_the_docs_name() -> None:
    people = {u["username"]: u["groups"] for u in REALM["users"] if "groups" in u}
    assert people == {
        "santosh": ["/procurement"],
        "leo": ["/legal"],
        "ravi": ["/risk"],
        "dana": ["/finance/ap"],
    }
    assert REALM["accessTokenLifespan"] == 300
    assert REALM["revokeRefreshToken"] is True
    assert REALM["bruteForceProtected"] is True
    assert REALM["adminEventsEnabled"] is True


RUN = (ROOT / "run.sh").read_text(encoding="utf-8")


def test_the_production_profile_runs_production_mode_on_a_private_postgres() -> None:
    kc, db = _service("keycloak-prod"), _service("keycloak-db")
    assert 'command: ["start", "--import-realm"]' in kc
    assert "start-dev" not in kc
    for setting in ("KC_DB: postgres", "KC_DB_URL_HOST: keycloak-db", 'KC_HOSTNAME_STRICT: "true"'):
        assert setting in kc, setting
    assert "KC_DB_PASSWORD: ${KEYCLOAK_DB_PASSWORD:-}" in kc
    assert "POSTGRES_PASSWORD: ${KEYCLOAK_DB_PASSWORD:-}" in db
    assert "ports:" not in db, "the database is reachable only on the compose network"
    assert "keycloak-db-data:/var/lib/postgresql" in db
    assert re.search(r"depends_on:\s+keycloak-db:\s+condition: service_healthy", kc)


def test_the_production_profile_serves_https_only_with_the_local_ca_certificate() -> None:
    kc, dev = _service("keycloak-prod"), _service("keycloak-dev")
    for setting in (
        'KC_HTTP_ENABLED: "false"',
        "KC_HOSTNAME: https://127.0.0.1:${KEYCLOAK_PORT:-18080}",
        "KC_HTTPS_CERTIFICATE_FILE: /opt/keycloak/conf/tls/server.crt",
        "KC_HTTPS_CERTIFICATE_KEY_FILE: /opt/keycloak/conf/tls/server.key",
        "KC_HTTP_MANAGEMENT_SCHEME: http",
        '- "127.0.0.1:${KEYCLOAK_PORT:-18080}:8443"',
        "- ${KEYCLOAK_TLS_DIR:-./.state/keycloak-tls}:/opt/keycloak/conf/tls:ro",
    ):
        assert setting in kc, setting
    assert ":8080" not in kc
    assert "start-dev" in dev, "auth-dev stays plain HTTP, for development only"
    assert ".state/" in (ROOT / ".gitignore").read_text(encoding="utf-8").split(), "the certificates stay out of git"
    assert 'KG_OIDC_ISSUER="${KG_OIDC_ISSUER:-https://127.0.0.1:${KEYCLOAK_PORT}/realms/kgpoc}"' in RUN
    assert 'KG_OIDC_CA_FILE="${KG_OIDC_CA_FILE:-${KEYCLOAK_TLS_DIR}/ca.crt}"' in RUN
    assert "python -m kg_poc.tls" in RUN.split("auth_init() {", 1)[1].split("\n}", 1)[0]


def test_the_production_profile_needs_its_database_password_before_it_starts() -> None:
    assert (
        '[ "$(auth_profile)" = prod ] && [ -z "${KEYCLOAK_DB_PASSWORD:-}" ] && missing+=(KEYCLOAK_DB_PASSWORD)' in RUN
    )
    assert "KEYCLOAK_DB_PASSWORD" in RUN.split("auth_init() {", 1)[1].split("\n}", 1)[0]


def test_the_integration_run_tests_a_throwaway_copy_of_the_production_profile() -> None:
    assert 'AUTH_PROD_TEST_PROJECT="${COMPOSE_PROJECT_NAME}-authprodtest"' in RUN
    start = RUN.split("auth_prod_test_start() {", 1)[1].split("\n}", 1)[0]
    down = RUN.split("auth_prod_test_down() {", 1)[1].split("\n}", 1)[0]
    for body in (start, down):
        assert '-p "$AUTH_PROD_TEST_PROJECT" --profile auth-prod' in body, "never the demo project"
    assert "down -v" in down
    env = RUN.split("auth_prod_test_env() {", 1)[1].split("\n}", 1)[0]
    for name in ("KEYCLOAK_PORT", "KEYCLOAK_ADMIN_PASSWORD", "KG_SYNC_CLIENT_SECRET", "KEYCLOAK_DB_PASSWORD"):
        assert f'{name}="$KEYCLOAK_PROD_TEST_' in env, name
    integration = RUN.split("  integration)\n", 1)[1].split("\n    ;;", 1)[0]
    assert "trap 'auth_test_down; auth_prod_test_down' EXIT" in integration
    assert 'wait_for_realm "$KEYCLOAK_PROD_TEST_URL" 150 "$KEYCLOAK_PROD_TEST_CA"' in integration
    assert 'KEYCLOAK_PROD_TEST_URL="https://127.0.0.1:' in integration
    assert 'KEYCLOAK_TLS_DIR="$AUTH_PROD_TEST_TLS_DIR"' in env
    assert "python -m kg_poc.tls" in start
    assert 'rm -rf "$AUTH_PROD_TEST_TLS_DIR"' in down


def test_jaeger_is_opt_in_and_bound_to_loopback() -> None:
    body = _service("jaeger")
    assert 'profiles: ["observability"]' in body
    ports = re.findall(r'- "([^"]+)"', body)
    assert ports
    assert all(port.startswith("127.0.0.1:") for port in ports)


def test_every_published_port_of_every_service_is_bound_to_loopback() -> None:
    """Bolt, the HTTP API, Neo4j Browser, Keycloak and Jaeger: nothing in the compose file listens on the network.

    These are the paths around the application's access filter (Neo4j Community has no roles), so only this machine
    may reach them. The database of auth-prod publishes no port at all.
    """
    published = re.findall(r'^\s+- "([^"]*:\d+)"\s*$', COMPOSE, flags=re.MULTILINE)
    assert len(published) >= 8, published
    assert all(port.startswith("127.0.0.1:") for port in published), published
    assert "network_mode: host" not in COMPOSE
    for internal in (":7474", ":7687"):
        assert any(p.startswith("127.0.0.1:") and p.endswith(internal) for p in published), internal
