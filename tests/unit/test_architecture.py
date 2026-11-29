"""The layering claims, enforced: core code depends on ports and the domain, never on an adapter or a driver."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "kg_poc"
CORE = ("domain", "ingest", "answering", "release", "docint")
FORBIDDEN_FOR_CORE = ("kg_poc.adapters", "kg_poc.retrieval", "kg_poc.composition", "kg_poc.cli", "neo4j")


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def _core_files() -> list[Path]:
    return [p for package in CORE for p in sorted((SRC / package).rglob("*.py"))]


def test_core_modules_import_no_adapter_driver_or_composition() -> None:
    offenders = {}
    for path in _core_files():
        bad = sorted(m for m in _imports(path) if any(m == f or m.startswith(f + ".") for f in FORBIDDEN_FOR_CORE))
        if bad:
            offenders[str(path.relative_to(SRC))] = bad
    assert not offenders, offenders


def test_domain_depends_only_on_the_standard_library_and_itself() -> None:
    for path in sorted((SRC / "domain").rglob("*.py")):
        outside = sorted(m for m in _imports(path) if m.startswith("kg_poc") and not m.startswith("kg_poc.domain"))
        assert not outside, f"{path.relative_to(SRC)} imports {outside}"


def test_only_the_composition_root_names_concrete_adapters() -> None:
    importers = {
        p.name
        for p in SRC.rglob("*.py")
        if "adapters" not in p.parts and any(m.startswith("kg_poc.adapters") for m in _imports(p))
    }
    assert importers == {"composition.py"}
