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
  compose)
    case "$*" in
      *" up "*) touch "$FAKE_LOG.up" ;;
      *" down "*) rm -f "$FAKE_LOG.up" ;;
      *"ps "*"--services"*) [ -f "$FAKE_LOG.up" ] && echo neo4j ;;
    esac
    exit 0 ;;
esac
exit 0
"""

FAKE_UV = """#!/bin/sh
echo "uv $*" >> "$FAKE_LOG"
if [ -n "$FAKE_UV_FAIL" ]; then
  case "$*" in *"$FAKE_UV_FAIL"*) echo "simulated failure" ; exit 1 ;; esac
fi
case "$*" in
  *pytest*) echo "7 passed in 0.10s" ;;
  *mypy*) echo "Success: no issues found in 9 source files" ;;
esac
exit 0
"""


class Sandbox:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        (self.root / "bin").mkdir()
        for name, body in (("docker", FAKE_DOCKER), ("uv", FAKE_UV)):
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

    def run(self, *args: str, owner: str = "", uv_fail: str = "") -> subprocess.CompletedProcess[str]:
        env = {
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
    assert result.returncode != 0
    assert result.stderr.index("usage: ./run.sh") < result.stderr.index("ask needs a question")
    assert "not running" not in result.stderr
    assert sandbox.calls() == "", "no Docker or uv call is made for a missing question"


def test_release_without_an_action_prints_usage(sandbox: Sandbox) -> None:
    result = sandbox.run("release")
    assert result.returncode != 0
    assert "usage: ./run.sh" in result.stderr
    assert "release needs an action" in result.stderr


def test_status_with_neo4j_stopped_prints_usage_then_the_fix(sandbox: Sandbox) -> None:
    result = sandbox.run("status")
    assert result.returncode != 0
    assert result.stderr.index("usage: ./run.sh") < result.stderr.index("neo4j is not running. Run ./run.sh up first.")


def test_ask_with_a_question_still_reports_a_stopped_neo4j(sandbox: Sandbox) -> None:
    result = sandbox.run("ask", "Which appliances can cook Chicken wings in Convection mode?")
    assert result.returncode != 0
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
    assert "compose --profile test down" not in sandbox.calls(), "the other clone's containers and volume are untouched"


def test_a_project_owned_by_this_folder_or_a_deleted_one_is_fine(sandbox: Sandbox) -> None:
    assert sandbox.run("down", owner=str(sandbox.project)).returncode == 0
    gone = sandbox.root / "deleted-clone"
    assert sandbox.run("down", owner=str(gone)).returncode == 0
    assert sandbox.calls().count("compose --profile test down") == 2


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


def test_unknown_command_and_no_command_exit_with_usage_status(sandbox: Sandbox) -> None:
    unknown = sandbox.run("frobnicate")
    assert unknown.returncode == 2
    assert "unknown command 'frobnicate'" in unknown.stderr
    assert "usage: ./run.sh" in unknown.stderr
    assert sandbox.run().returncode == 2


def test_verify_runs_every_stage_in_order_and_prints_a_pass_table(sandbox: Sandbox) -> None:
    result = sandbox.run("verify")
    assert result.returncode == 0, result.stdout + result.stderr
    stages = ["check", "unit", "reset+up", "seed", "demo", "offline-demo", "integration"]
    positions = [result.stdout.index(f"\n{name} ") for name in stages]
    assert positions == sorted(positions)
    assert "total" in result.stdout
    assert result.stdout.count(" PASS ") == len(stages) + 1
    assert "FAIL" not in result.stdout
    assert "7 passed in 0.10s" in result.stdout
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
