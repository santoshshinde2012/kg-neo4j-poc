"""run.sh behavior that needs no Docker: usage before environment errors, and the compose project guard.

A copy of run.sh runs in a temp folder with tiny ``docker`` and ``uv`` stand-ins on PATH.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

FAKE_DOCKER = """#!/bin/sh
echo "docker $* project=$COMPOSE_PROJECT_NAME" >> "$FAKE_LOG"
case "$1" in
  info) exit 0 ;;
  ps) [ -n "$FAKE_OWNER" ] && echo "$FAKE_OWNER"; exit 0 ;;
  run) [ -n "$FAKE_SCAN_FAIL" ] && case "$*" in *"$FAKE_SCAN_FAIL"*) exit 1 ;; esac; exit 0 ;;
  compose)
    case "$*" in
      *"config --images"*) printf '%s\n' ${FAKE_IMAGES:-db:1@sha256:aa web:2@sha256:bb} ;;
      *" up "*) touch "$FAKE_LOG.up" ;;
      *" down "*) rm -f "$FAKE_LOG.up" ;;
      *"ps "*"--services"*) [ -f "$FAKE_LOG.up" ] && printf 'neo4j\nkeycloak-dev\n' ;;
    esac
    exit 0 ;;
esac
exit 0
"""

FAKE_UV = """#!/bin/sh
echo "uv $*" >> "$FAKE_LOG"
[ -z "$FAKE_ENV_LOG" ] || { echo "--- uv $*"; env; } >> "$FAKE_ENV_LOG"
if [ -n "$FAKE_UV_FAIL" ]; then
  case "$*" in *"$FAKE_UV_FAIL"*) echo "simulated failure" ; exit 1 ;; esac
fi
case "$*" in
  *pytest*) echo "TOTAL   100   5   20   2   91%"; echo "7 passed in 0.10s" ;;
  *mypy*) echo "Success: no issues found in 9 source files" ;;
esac
exit 0
"""


FAKE_CURL = """#!/bin/sh
echo "curl $*" >> "$FAKE_LOG"
exit 0
"""


class Sandbox:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        (self.root / "bin").mkdir()
        for name, body in (("docker", FAKE_DOCKER), ("uv", FAKE_UV), ("curl", FAKE_CURL)):
            path = self.root / "bin" / name
            path.write_text(body)
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        self.project = self.root / "clone"
        self.project.mkdir()
        script = self.project / "run.sh"
        shutil.copy(ROOT / "run.sh", script)
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        self.log = self.root / "calls.log"
        self.log.write_text("")

    def run(
        self, *args: str, owner: str = "", uv_fail: str = "", extra_env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = {
            **(extra_env or {}),
            "FAKE_UV_FAIL": uv_fail,
            "PATH": f"{self.root / 'bin'}:/usr/bin:/bin",
            "HOME": str(self.root),
            "FAKE_LOG": str(self.log),
            "FAKE_OWNER": owner,
        }
        return subprocess.run(  # noqa: S603 - fixed local script
            [str(self.project / "run.sh"), *args], env=env, capture_output=True, text=True, check=False, timeout=60
        )

    def calls(self) -> str:
        return self.log.read_text()


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def test_ask_without_a_question_prints_usage_before_anything_else(sandbox: Sandbox) -> None:
    result = sandbox.run("ask")
    assert result.returncode == 2
    assert result.stderr.index("usage: ./run.sh") < result.stderr.index("ask needs a question")
    assert "not running" not in result.stderr
    assert sandbox.calls() == "", "no Docker or uv call is made for a missing question"


def test_release_without_an_action_prints_usage(sandbox: Sandbox) -> None:
    result = sandbox.run("release")
    assert result.returncode == 2
    assert "usage: ./run.sh" in result.stderr
    assert "release needs an action" in result.stderr


def test_status_with_neo4j_stopped_prints_usage_then_the_fix(sandbox: Sandbox) -> None:
    result = sandbox.run("status")
    assert result.returncode == 2, "Neo4j unreachable is status 2, as in the command line"
    assert result.stderr.index("usage: ./run.sh") < result.stderr.index("neo4j is not running. Run ./run.sh up first.")


def test_ask_with_a_question_still_reports_a_stopped_neo4j(sandbox: Sandbox) -> None:
    result = sandbox.run("ask", "Which appliances can cook Chicken wings in Convection mode?")
    assert result.returncode == 2
    assert "neo4j is not running. Run ./run.sh up first." in result.stderr


def test_default_project_name_is_kept_and_can_be_overridden_in_env(sandbox: Sandbox) -> None:
    sandbox.run("down")
    assert "project=kg-neo4j-poc" in sandbox.calls()
    (sandbox.project / ".env").write_text("COMPOSE_PROJECT_NAME=my-second-clone\n")
    sandbox.log.write_text("")
    sandbox.run("down")
    assert "project=my-second-clone" in sandbox.calls()
    assert "project=kg-neo4j-poc" not in sandbox.calls()


def test_a_project_owned_by_another_existing_folder_is_not_touched(sandbox: Sandbox) -> None:
    other = sandbox.root / "other-clone"
    other.mkdir()
    for command in ("down", "reset"):
        result = sandbox.run(command, owner=str(other))
        assert result.returncode != 0
        assert "already belongs to" in result.stderr
        assert "COMPOSE_PROJECT_NAME" in result.stderr
    assert " down " not in sandbox.calls(), "the other clone's containers are untouched"
    assert "volume rm" not in sandbox.calls(), "the other clone's volume is untouched"


def test_a_project_owned_by_this_folder_or_a_deleted_one_is_fine(sandbox: Sandbox) -> None:
    assert sandbox.run("down", owner=str(sandbox.project)).returncode == 0
    gone = sandbox.root / "deleted-clone"
    assert sandbox.run("down", owner=str(gone)).returncode == 0
    assert sandbox.calls().count("--profile auth-prod down") == 2


def _commands_in_help() -> set[str]:
    text = (ROOT / "run.sh").read_text()
    block = text.split("usage: ./run.sh <command> [args]")[1].split("Exit status:")[0]
    return {line.split()[0] for line in block.splitlines() if line.startswith("  ") and not line.startswith("   ")}


def _commands_in_dispatch() -> set[str]:
    text = (ROOT / "run.sh").read_text().split('case "$cmd" in')[1]
    labels = re.findall(r"^  ([a-z][a-z-]*)\)", text, flags=re.MULTILINE)
    return set(labels) - {"help"}


def test_help_lists_every_command_the_script_dispatches(sandbox: Sandbox) -> None:
    assert _commands_in_help() - {"help"} == _commands_in_dispatch()
    result = sandbox.run("help")
    assert result.returncode == 0
    assert "Exit status" in result.stdout


def test_help_names_every_docs_action_of_the_command_line() -> None:
    import argparse

    from kg_poc import cli

    parser = cli._parser()
    top = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    docs = next(a for a in top.choices["docs"]._actions if isinstance(a, argparse._SubParsersAction))
    text = (ROOT / "run.sh").read_text().split("usage: ./run.sh <command> [args]")[1].split("Verify")[0]
    missing = sorted(name for name in docs.choices if not re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text))
    assert not missing, f"./run.sh help leaves out the docs actions {missing}"


def test_unknown_command_and_no_command_exit_with_usage_status(sandbox: Sandbox) -> None:
    unknown = sandbox.run("frobnicate")
    assert unknown.returncode == 2
    assert "unknown command 'frobnicate'" in unknown.stderr
    assert "usage: ./run.sh" in unknown.stderr
    assert sandbox.run().returncode == 2


def test_verify_runs_every_stage_in_order_and_prints_a_pass_table(sandbox: Sandbox) -> None:
    result = sandbox.run("verify")
    assert result.returncode == 0, result.stdout + result.stderr
    stages = ["check", "unit", "reset+up", "seed", "demo", "health", "offline-demo", "integration"]
    positions = [result.stdout.index(f"\n{name} ") for name in stages]
    assert positions == sorted(positions)
    assert "total" in result.stdout
    assert result.stdout.count(" PASS ") == len(stages) + 1
    assert "FAIL" not in result.stdout
    assert "7 passed, coverage 91%" in result.stdout
    assert (sandbox.project / "results" / "verify" / "0-check.log").is_file()


def test_verify_reports_a_failing_stage_and_exits_non_zero(sandbox: Sandbox) -> None:
    result = sandbox.run("verify", uv_fail="pytest")
    assert result.returncode == 1
    table = result.stdout
    assert re.search(r"^unit +FAIL", table, flags=re.MULTILINE)
    assert re.search(r"^check +PASS", table, flags=re.MULTILINE)
    assert re.search(r"^total +FAIL", table, flags=re.MULTILINE)
    assert "logs are in results/verify/" in table


def test_verify_skips_docker_stages_when_neo4j_does_not_start(sandbox: Sandbox) -> None:
    result = sandbox.run("verify", uv_fail="schema")
    assert result.returncode == 1
    assert "SKIP" in result.stdout
    assert "Neo4j did not start" in result.stdout


def test_run_script_is_executable_in_the_repository() -> None:
    assert os.access(ROOT / "run.sh", os.X_OK)


def test_verify_reports_the_coverage_percent(sandbox: Sandbox) -> None:
    result = sandbox.run("verify")
    assert re.search(r"^unit +PASS +\d+s +7 passed, coverage 91%$", result.stdout, flags=re.MULTILINE), result.stdout


@pytest.mark.parametrize(
    ("env", "fragment"),
    [
        ({"NEO4J_BOLT_PORT": "abc"}, "NEO4J_BOLT_PORT='abc' must be a port number"),
        ({"NEO4J_HTTP_PORT": "80"}, "NEO4J_HTTP_PORT='80' must be a port number between 1024 and 65535"),
        ({"NEO4J_HTTP_PORT": "17687"}, "must all differ"),
        ({"NEO4J_PASSWORD": "short"}, "NEO4J_PASSWORD must be at least 8 characters"),
        ({"NEO4J_PASSWORD": '"quoted-secret"'}, "starts with a quote"),
        ({"COMPOSE_PROJECT_NAME": "My Clone"}, "COMPOSE_PROJECT_NAME='My Clone' must start with"),
    ],
)
def test_a_bad_environment_is_reported_clearly_and_exits_2(
    sandbox: Sandbox, env: dict[str, str], fragment: str
) -> None:
    result = sandbox.run("up", extra_env=env)
    assert result.returncode == 2
    assert "invalid settings" in result.stderr
    assert fragment in result.stderr
    assert sandbox.calls() == "", "nothing is started when the settings are invalid"


def test_every_bad_setting_is_listed_in_one_message(sandbox: Sandbox) -> None:
    result = sandbox.run("up", extra_env={"NEO4J_BOLT_PORT": "abc", "NEO4J_PASSWORD": "short"})
    assert result.stderr.count("\n  - ") == 2


def test_restore_needs_a_file_and_an_explicit_yes(sandbox: Sandbox) -> None:
    missing = sandbox.run("restore")
    assert missing.returncode == 2
    assert "restore needs a backup file" in missing.stderr
    absent = sandbox.run("restore", "nope.tar.gz", "--yes")
    assert "backup file not found" in absent.stderr
    archive = sandbox.root / "b.tar.gz"
    shutil.make_archive(str(archive.with_suffix("").with_suffix("")), "gztar", root_dir=sandbox.root / "bin")
    unconfirmed = sandbox.run("restore", str(archive))
    assert unconfirmed.returncode == 2
    assert "--yes" in unconfirmed.stderr
    assert "stop" not in sandbox.calls(), "nothing is stopped or replaced without --yes"


def test_backup_stops_copies_and_restarts_neo4j(sandbox: Sandbox) -> None:
    sandbox.run("up")  # the fake docker now reports neo4j as running
    sandbox.log.write_text("")
    dest = sandbox.root / "out" / "snap.tar.gz"
    result = sandbox.run("backup", str(dest))
    assert result.returncode == 0, result.stderr
    calls = sandbox.calls()
    assert calls.index("compose stop") < calls.index("compose run") < calls.index("compose up")
    assert "--entrypoint tar neo4j czf /backup/snap.tar.gz" in calls


def test_the_lock_file_is_enforced_for_every_uv_call(sandbox: Sandbox) -> None:
    sandbox.run("up")
    calls = sandbox.calls()
    assert "uv sync --quiet --locked" in calls
    assert "uv run --locked kgpoc" in calls


ADMIN_SECRETS = {
    "NEO4J_PASSWORD": "admin-neo4j-secret",
    "KEYCLOAK_ADMIN_PASSWORD": "admin-keycloak-secret",
    "KEYCLOAK_DB_PASSWORD": "admin-database-secret",
}


def _env_of(log: Path, command: str) -> dict[str, str]:
    """The environment the fake uv saw for the last call whose arguments contain ``command``."""
    block = log.read_text().split("--- uv ")
    last = [b for b in block if command in b.split("\n", 1)[0]][-1]
    return dict(line.split("=", 1) for line in last.splitlines()[1:] if "=" in line)


def test_up_creates_the_answering_account_without_putting_its_password_on_a_command_line(sandbox: Sandbox) -> None:
    result = sandbox.run("up", extra_env=ADMIN_SECRETS)
    assert result.returncode == 0, result.stderr
    password_file = sandbox.project / ".state" / "neo4j-app-password"
    assert stat.S_IMODE(password_file.stat().st_mode) == 0o600
    password = password_file.read_text().strip()
    assert len(password) >= 32
    calls = sandbox.calls()
    assert "compose exec -T -e KGPOC_APP_USER -e KGPOC_APP_PASSWORD neo4j" in calls
    assert "CREATE OR REPLACE USER" in calls
    assert password not in calls + result.stdout + result.stderr
    assert "ask and api use the account kgpoc_app" in result.stdout


@pytest.mark.parametrize(
    ("args", "kgpoc"),
    [
        (("ask", "Which appliances can cook Chicken wings?"), "kgpoc ask"),
        (("api",), "kgpoc serve"),
        (("docs", "ask", "Who supplies Sensor-Y?"), "kgpoc docs ask"),
        (("docs", "search", "Sensor-Y"), "kgpoc docs search"),
    ],
)
def test_answering_commands_run_as_the_app_account_in_read_mode_without_admin_secrets(
    sandbox: Sandbox, args: tuple[str, ...], kgpoc: str
) -> None:
    env_log = sandbox.root / "env.log"
    assert sandbox.run("up", extra_env=ADMIN_SECRETS).returncode == 0
    result = sandbox.run(*args, extra_env={**ADMIN_SECRETS, "FAKE_ENV_LOG": str(env_log)})
    assert result.returncode == 0, result.stderr
    env = _env_of(env_log, kgpoc)
    assert env["NEO4J_USER"] == "kgpoc_app"
    assert env["KG_NEO4J_READ_ONLY"] == "1"
    assert env["NEO4J_PASSWORD"] == (sandbox.project / ".state" / "neo4j-app-password").read_text().strip()
    assert not set(ADMIN_SECRETS.values()) & set(env.values()), "no administrator secret reaches the answering process"


def test_publishing_commands_keep_the_administrator_account(sandbox: Sandbox) -> None:
    env_log = sandbox.root / "env.log"
    assert sandbox.run("up", extra_env=ADMIN_SECRETS).returncode == 0
    assert sandbox.run("docs", "ingest", extra_env={**ADMIN_SECRETS, "FAKE_ENV_LOG": str(env_log)}).returncode == 0
    env = _env_of(env_log, "kgpoc docs ingest")
    assert env["NEO4J_PASSWORD"] == "admin-neo4j-secret"
    assert "KG_NEO4J_READ_ONLY" not in env


def test_a_bad_app_account_name_is_reported_before_docker(sandbox: Sandbox) -> None:
    result = sandbox.run("up", extra_env={"NEO4J_APP_USER": "app; DROP USER neo4j"})
    assert result.returncode == 2
    assert "NEO4J_APP_USER='app; DROP USER neo4j' must start with a letter" in result.stderr
    assert "compose" not in sandbox.calls()


def test_reset_keeps_the_keycloak_certificate(sandbox: Sandbox) -> None:
    state = sandbox.project / ".state"
    (state / "keycloak-tls").mkdir(parents=True)
    (state / "keycloak-tls" / "ca.crt").write_text("x")
    (state / "neo4j-app-password").write_text("x")
    (state / "passages").mkdir()
    assert sandbox.run("reset").returncode == 0
    assert sorted(p.name for p in state.iterdir()) == ["keycloak-tls"]


def test_auth_without_an_action_prints_usage_and_exits_2(sandbox: Sandbox) -> None:
    result = sandbox.run("auth")
    assert result.returncode == 2
    assert "usage: ./run.sh" in result.stderr
    assert "auth needs an action" in result.stderr


def test_auth_up_refuses_to_start_without_its_secrets(sandbox: Sandbox) -> None:
    result = sandbox.run("auth", "up")
    assert result.returncode == 1
    assert "KEYCLOAK_ADMIN_PASSWORD" in result.stderr
    assert "./run.sh auth init" in result.stderr
    assert "auth-dev up" not in sandbox.calls()


def test_auth_init_writes_random_secrets_to_a_private_env_file_and_prints_none(sandbox: Sandbox) -> None:
    shutil.copy(ROOT / ".env.example", sandbox.project / ".env.example")
    result = sandbox.run("auth", "init")
    assert result.returncode == 0, result.stderr
    env = sandbox.project / ".env"
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    values = dict(
        line.split("=", 1) for line in env.read_text().splitlines() if line and not line.startswith("#") and "=" in line
    )
    secrets = [values[k] for k in ("KEYCLOAK_ADMIN_PASSWORD", "KG_SYNC_CLIENT_SECRET", "KEYCLOAK_DB_PASSWORD")]
    assert all(len(v) >= 32 for v in secrets)
    assert len(set(secrets)) == 3
    assert not any(v in result.stdout + result.stderr for v in secrets)
    assert "uv run --locked python -m kg_poc.tls ./.state/keycloak-tls" in sandbox.calls()
    assert "auth-prod serves HTTPS" in result.stdout
    again = sandbox.run("auth", "init")
    assert "already has every Keycloak secret" in again.stdout
    assert env.read_text().count("KEYCLOAK_ADMIN_PASSWORD=") == 1


def test_auth_up_with_secrets_starts_the_chosen_profile_and_waits_for_the_realm(sandbox: Sandbox) -> None:
    secrets = {"KEYCLOAK_ADMIN_PASSWORD": "a" * 24, "KG_SYNC_CLIENT_SECRET": "b" * 24, "KEYCLOAK_DB_PASSWORD": "c" * 24}
    result = sandbox.run("auth", "up", extra_env=secrets)
    assert result.returncode == 0, result.stderr
    assert "--profile auth-dev up -d --wait keycloak-dev" in sandbox.calls()
    assert "/realms/kgpoc/.well-known/openid-configuration" in sandbox.calls()
    assert "curl -fsS -o /dev/null http://127.0.0.1:18080/realms/kgpoc/" in sandbox.calls()
    assert "auth-dev is plain HTTP for development" in result.stdout
    sandbox.log.write_text("")
    no_cert = sandbox.run("auth", "up", extra_env={**secrets, "KG_AUTH_PROFILE": "prod"})
    assert no_cert.returncode != 0
    assert "auth-prod serves HTTPS and needs a certificate" in no_cert.stderr
    assert "up -d" not in sandbox.calls()
    tls = sandbox.project / ".state" / "keycloak-tls"
    tls.mkdir(parents=True)
    for name in ("ca.crt", "server.crt", "server.key"):
        (tls / name).write_text("x")
    prod = sandbox.run("auth", "up", extra_env={**secrets, "KG_AUTH_PROFILE": "prod"})
    assert prod.returncode == 0, prod.stderr
    assert "--profile auth-prod up -d --wait keycloak-prod" in sandbox.calls()
    assert "stop keycloak-dev" in sandbox.calls()
    assert (
        "curl -fsS --cacert ./.state/keycloak-tls/ca.crt -o /dev/null https://127.0.0.1:18080/realms/kgpoc/"
        in sandbox.calls()
    )


def test_reset_deletes_the_neo4j_volume_only(sandbox: Sandbox) -> None:
    assert sandbox.run("reset").returncode == 0
    calls = sandbox.calls()
    assert "volume rm kg-neo4j-poc_neo4j-data" in calls
    assert "keycloak" not in calls.split("volume rm", 1)[1]


def test_a_bad_auth_profile_or_equal_keycloak_ports_are_reported(sandbox: Sandbox) -> None:
    result = sandbox.run("auth", "up", extra_env={"KG_AUTH_PROFILE": "staging", "KEYCLOAK_TEST_PORT": "18080"})
    assert result.returncode == 2
    assert "KG_AUTH_PROFILE='staging' must be dev or prod" in result.stderr
    assert "KEYCLOAK_PORT and KEYCLOAK_TEST_PORT must differ" in result.stderr


def test_auth_login_whoami_and_logout_run_the_python_command_once_keycloak_is_up(sandbox: Sandbox) -> None:
    assert sandbox.run("auth", "whoami").returncode == 2
    secrets = {"KEYCLOAK_ADMIN_PASSWORD": "a" * 24, "KG_SYNC_CLIENT_SECRET": "b" * 24}
    assert sandbox.run("auth", "up", extra_env=secrets).returncode == 0
    for action in (["login", "--browser"], ["whoami", "--json"], ["logout"]):
        result = sandbox.run("auth", *action)
        assert result.returncode == 0, result.stderr
        assert f"uv run --locked kgpoc auth {' '.join(action)}" in sandbox.calls()


def test_deps_audit_exports_the_lock_and_runs_a_pinned_pip_audit(sandbox: Sandbox) -> None:
    result = sandbox.run("deps-audit")
    assert result.returncode == 0, result.stderr
    calls = sandbox.calls()
    assert "uv export --locked --all-groups --no-emit-project" in calls
    assert re.search(r"uv tool run pip-audit@\d+\.\d+\.\d+ --disable-pip", calls)
    assert calls.index("uv export") < calls.index("uv tool run")


def test_deps_audit_fails_when_pip_audit_finds_a_vulnerability(sandbox: Sandbox) -> None:
    assert sandbox.run("deps-audit", uv_fail="pip-audit").returncode == 1


def test_sbom_exports_the_locked_runtime_packages_as_cyclonedx(sandbox: Sandbox) -> None:
    result = sandbox.run("sbom", "out/bom.json")
    assert result.returncode == 0, result.stderr
    assert "uv export --locked --no-dev --format cyclonedx1.5 --quiet -o out/bom.json" in sandbox.calls()
    assert "wrote out/bom.json" in result.stdout


def test_scan_images_scans_every_compose_image_with_the_pinned_scanner(sandbox: Sandbox) -> None:
    ignore = sandbox.project / "deploy" / "scan" / "trivyignore.yaml"
    ignore.parent.mkdir(parents=True)
    ignore.write_text("vulnerabilities: []\n")
    result = sandbox.run("scan-images")
    assert result.returncode == 0, result.stderr
    scans = [line for line in sandbox.calls().splitlines() if line.startswith("docker run")]
    assert len(scans) == 2
    for line, image in zip(scans, ("db:1@sha256:aa", "web:2@sha256:bb"), strict=True):
        assert re.search(r"aquasec/trivy:\d+\.\d+\.\d+@sha256:[0-9a-f]{64} image ", line)
        assert "--severity HIGH,CRITICAL --ignore-unfixed --ignorefile /scan/ignore.yaml --exit-code 1" in line
        assert "--cap-drop ALL" in line
        assert line.split(" project=")[0].endswith(image)
    assert "scan-images: PASS" in result.stdout


def test_scan_images_fails_on_a_finding_or_an_image_without_a_digest(sandbox: Sandbox) -> None:
    ignore = sandbox.project / "deploy" / "scan" / "trivyignore.yaml"
    ignore.parent.mkdir(parents=True)
    ignore.write_text("vulnerabilities: []\n")
    found = sandbox.run("scan-images", extra_env={"FAKE_SCAN_FAIL": "web:2"})
    assert found.returncode == 1
    assert "FAIL  web:2@sha256:bb" in found.stdout
    assert "PASS  db:1@sha256:aa" in found.stdout
    unpinned = sandbox.run("scan-images", extra_env={"FAKE_IMAGES": "db:latest"})
    assert unpinned.returncode == 1
    assert "db:latest is not pinned by digest" in unpinned.stdout
