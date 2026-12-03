"""The layering claims, enforced: core code depends on ports and the domain, never on an adapter or a driver."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "kg_poc"
CORE = ("domain", "ingest", "answering", "release", "docint", "auth")
FORBIDDEN_FOR_CORE = (
    "kg_poc.adapters",
    "kg_poc.retrieval",
    "kg_poc.composition",
    "kg_poc.cli",
    "neo4j",
    "kg_poc.telemetry",  # tracing is a port (RetrievalTracer); OpenTelemetry is wired in
    "opentelemetry",
)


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


def test_only_the_composition_root_and_wiring_name_concrete_adapters() -> None:
    importers = {
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if "adapters" not in p.parts and any(m.startswith("kg_poc.adapters") for m in _imports(p))
    }
    assert {i for i in importers if not i.startswith("wiring/")} == {"composition.py"}


# Network and child processes are the document-intelligence core's side effects. They live in kg_poc.adapters.docint,
# so the core stays testable without a model server, ClamAV, Tesseract or LibreOffice. Reading local files stays in
# the core on purpose: reading a document from disk is what its readers are for.
DOCINT_FORBIDDEN = ("subprocess", "urllib", "http", "socket", "ssl", "multiprocessing", "resource")


def test_docint_and_auth_cores_open_no_network_connection_and_start_no_process() -> None:
    offenders = {}
    for path in sorted([*(SRC / "docint").rglob("*.py"), *(SRC / "auth").rglob("*.py")]):
        bad = sorted(m for m in _imports(path) if m.split(".")[0] in DOCINT_FORBIDDEN)
        if bad:
            offenders[str(path.relative_to(SRC))] = bad
    assert not offenders, offenders


def test_the_access_rules_know_nothing_about_sign_in() -> None:
    access = _imports(SRC / "docint" / "access.py")
    assert not {m for m in access if m.startswith(("kg_poc.auth", "jwt", "keyring", "fastapi"))}, sorted(access)


def test_the_command_line_is_one_package_that_nothing_else_imports() -> None:
    assert not (SRC / "cli.py").exists(), "command modules live in kg_poc/cli/"
    assert not list(SRC.glob("cli_*.py")), "command modules live in kg_poc/cli/"
    assert {p.name for p in (SRC / "cli").glob("*.py")} == {
        "__init__.py",
        "__main__.py",
        "args.py",
        "auth.py",
        "docs.py",
        "failure.py",
        "ops.py",
        "release.py",
        "requester.py",
        "serve.py",
    }
    importers = {
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if "cli" not in p.parts and any(m == "kg_poc.cli" or m.startswith("kg_poc.cli.") for m in _imports(p))
    }
    assert importers == set(), f"only the command line may import kg_poc.cli: {sorted(importers)}"


def test_python_dash_m_kg_poc_cli_still_runs_the_command_line() -> None:
    import subprocess
    import sys

    done = subprocess.run([sys.executable, "-m", "kg_poc.cli", "--help"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    assert "docs" in done.stdout
