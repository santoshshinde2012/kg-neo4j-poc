"""docs/production-readiness.md: its recorded drill is the real one, its statuses are from a fixed list, and what it
says about the container and the dependencies is true of the files."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = (ROOT / "docs" / "production-readiness.md").read_text(encoding="utf-8")
STATUSES = {"done", "partial", "not built", "separate task", "by design none"}


def test_the_page_embeds_the_recorded_restore_drill_exactly() -> None:
    drill = (ROOT / "examples" / "ops" / "restore-drill.txt").read_text(encoding="utf-8").rstrip("\n")
    assert f"```text\n{drill}\n```" in DOC
    assert drill.splitlines()[-1].startswith("restore drill passed")


def test_the_drill_script_is_valid_shell_and_runs_the_real_commands() -> None:
    script = ROOT / "scripts" / "restore_drill.sh"
    assert subprocess.run(["bash", "-n", str(script)], check=False).returncode == 0  # noqa: S603, S607
    text = script.read_text(encoding="utf-8")
    for command in ("backup", "restore", "seed v2", "health"):
        assert f"run {command}" in text or f"run {command.split()[0]}" in text


def test_every_checklist_row_has_one_of_the_allowed_statuses() -> None:
    section = DOC.split("## Checklist", 1)[1].split("## What changed", 1)[0]
    rows = re.findall(r"^\| (?!Item|---)([^|]+) \| ([^|]+) \|", section, flags=re.M)
    assert len(rows) >= 20
    assert {status.strip() for _, status in rows} <= STATUSES


def test_the_page_covers_every_swap_the_user_asked_about() -> None:
    swaps = DOC.split("## What a production deployment would swap", 1)[1].split("## Checklist", 1)[0]
    for part in (
        "Embedder",
        "Vision model",
        "Neo4j edition and clustering",
        "Secrets",
        "Malware scanning",
        "Observability",
    ):
        assert f"| {part} |" in swaps, part


def test_the_container_claims_are_true_of_the_compose_file() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert 'user: "7474:7474"' in compose
    assert "no-new-privileges:true" in compose
    assert re.search(r"image: neo4j:[\w.-]+@sha256:[0-9a-f]{64}", compose)
    # every Linux capability is dropped for Neo4j, Keycloak and Jaeger (PostgreSQL's entrypoint needs its own)
    assert compose.count("cap_drop: [ALL]") == 3
    jaeger = compose[compose.index("  jaeger:") :]
    assert "read_only: true" in jaeger
    assert 'NEO4J_dbms_security_allow__csv__import__from__file__urls: "false"' in compose
    assert compose.count('"127.0.0.1:') == compose.count('- "') - compose.count('- "CMD')


def test_runtime_dependencies_have_upper_bounds() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    block = pyproject.split("dependencies = [", 1)[1].split("]", 1)[0]
    for line in re.findall(r'"([^"]+)"', block):
        assert "<" in line, f"{line} has no upper bound"


def test_neo4j_stops_a_runaway_transaction_on_the_server() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    settings = dict(re.findall(r"^\s+(NEO4J_db_\w+): (\S+)$", compose, flags=re.MULTILINE))
    assert settings["NEO4J_db_transaction_timeout"] == "300s"
    assert settings["NEO4J_db_memory_transaction_max"] == "256m"
    assert settings["NEO4J_db_memory_transaction_total_max"] == "384m"
    heap = re.search(r"NEO4J_server_memory_heap_max__size: (\d+)m", compose)
    assert heap is not None
    assert int(heap.group(1)) > 384, "the transaction memory limits must fit inside the heap"
    operations = (ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
    for name in ("db.transaction.timeout", "db.memory.transaction.max", "db.memory.transaction.total.max"):
        assert f"`{name}`" in operations, name


def test_every_audit_row_cites_a_source_and_has_an_allowed_status() -> None:
    section = DOC.split("## Best-practice audit", 1)[1]
    rows = re.findall(r"^\| (?!Practice|---)([^|]+) \| ([^|]+) \| ([^|]+) \|", section, flags=re.M)
    assert len(rows) >= 20
    for practice, source, status in rows:
        assert "](https://" in source, practice
        assert status.strip() in {"present", "fixed", "partial", "not applicable"}, practice
