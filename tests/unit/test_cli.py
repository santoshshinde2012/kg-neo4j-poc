from __future__ import annotations

import json

import pytest

from kg_poc.cli import main


def test_offline_demo_runs_end_to_end(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "demo"]) == 0
    out = capsys.readouterr().out
    assert "[FAIL] evidence-alignment" in out
    assert "active release is still R0001" in out
    assert "active release: R0001 (was R0003)" in out
    assert "Status: needs_context" in out
    assert "Status: ambiguous_name" in out


def test_offline_ask_without_release_is_explicit(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "ask", "Which appliances can cook Chicken wings in Convection mode?", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == "evidence_unavailable"


def test_offline_seed_and_ingest_report(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "seed", "v1"]) == 0
    assert "activated: readers now use R0001" in capsys.readouterr().out
    assert main(["--offline", "ingest-report", "v2"]) == 0
    out = capsys.readouterr().out
    assert "held for review (not published to the graph): 3" in out
    assert "MAN-700@1 (manuals/steam-oven-700-manual-scan.png)" in out


def test_offline_release_commands_report_errors(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--offline", "release", "rollback"]) == 1
    assert "no previous release" in capsys.readouterr().err
    assert main(["--offline", "release", "build", "v1", "--fault", "drop-passages:MAN-600"]) == 1
    assert main(["--offline", "release", "list"]) == 0
    assert main(["--offline", "release", "active"]) == 0
    assert "no active release" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="not found"):
        main(["--offline", "seed", "nope"])


def test_offline_ask_accepts_every_context_flag(capsys: pytest.CaptureFixture[str]) -> None:
    question = "Which appliances can cook Chicken wings in Convection mode, and at what temperature?"
    args = ["--offline", "ask", question, "--region", "EU", "--accessory", "Wire rack", "--cook-time", "25 minutes"]
    assert main([*args, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == "evidence_unavailable", "flags parse; an offline process has no seeded release"
