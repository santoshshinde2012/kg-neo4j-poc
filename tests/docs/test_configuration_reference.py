"""docs/configuration.md names every environment variable the code, run.sh and docker-compose.yml read."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")


def _variables() -> set[str]:
    found: set[str] = set()
    config = (ROOT / "src" / "kg_poc" / "config.py").read_text(encoding="utf-8")
    found.update(re.findall(r'(?:e\.get|_number\(e),?\s*\(?"([A-Z][A-Z0-9_]+)"', config))
    for name in ("run.sh", "docker-compose.yml"):
        found.update(re.findall(r"\$\{([A-Z][A-Z0-9_]+)", (ROOT / name).read_text(encoding="utf-8")))
    return found


def test_the_configuration_reference_names_every_variable() -> None:
    variables = _variables()
    assert {"KG_BACKEND", "NEO4J_URI", "KG_PII", "COMPOSE_PROJECT_NAME", "NEO4J_TEST_URI"} <= variables
    missing = sorted(v for v in variables if f"`{v}`" not in PAGE and not v.startswith(("VERIFY_", "PIPESTATUS")))
    assert not missing, f"add to docs/configuration.md: {missing}"


def test_the_configuration_reference_does_not_name_a_variable_nothing_reads() -> None:
    named = set(re.findall(r"`((?:KG|NEO4J|COMPOSE)_[A-Z0-9_]+)`", PAGE))
    sources = (
        "".join(
            p.read_text(encoding="utf-8") for p in [ROOT / "run.sh", ROOT / "docker-compose.yml", ROOT / ".env.example"]
        )
        + "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src").rglob("*.py"))
        + "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").rglob("*.py"))
    )
    assert not sorted(v for v in named if v not in sources)
