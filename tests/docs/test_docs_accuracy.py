"""What the docs present exists and parses: every documented command line, path, setting, gate and answer status."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

import pytest

from kg_poc.cli import _parser
from kg_poc.domain.answers import AnswerStatus
from tests.helpers import project_text

ROOT = Path(__file__).resolve().parents[2]
DOCS = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *sorted((ROOT / "docs").rglob("*.md"))]
FENCE = re.compile(r"^```(\w*)\n(.*?)^```", re.MULTILINE | re.DOTALL)
SPAN = re.compile(r"`([^`\n]+)`")

# Commands that run through the Python CLI; the rest of run.sh is shell and Docker and has no argument parser.
CLI_COMMANDS = {"seed", "ask", "release", "ingest-report", "health", "docs"}
# Paths that are created by running something (or are the user's own file), so they need not exist in a clone.
GENERATED = (
    ".env",
    ".models",  # written by ./run.sh models, absent in a fresh clone
    ".state",
    "backups",
    "results/verify",
    "results/check-output.txt",
    "results/unit-output.txt",
    "results/integration-output.txt",
    "results/verify-summary.txt",
    ".coverage",
    "htmlcov",
)


def _text(doc: Path) -> str:
    return doc.read_text(encoding="utf-8")


def _run_sh_lines(doc: Path) -> list[str]:
    """Every ./run.sh command line in a fenced bash block, with continuation lines joined and comments removed."""
    lines: list[str] = []
    for lang, body in FENCE.findall(_text(doc)):
        if lang not in {"bash", "sh", "shell"}:
            continue
        joined = re.sub(r"\\\n\s*", " ", body)
        for raw in joined.splitlines():
            line = re.sub(r"\s+#.*$", "", raw.strip())
            if line.startswith("./run.sh "):
                lines.append(line)
    return lines


def _cli_args(line: str) -> list[str]:
    tokens = shlex.split(line)[1:]
    if tokens[0] == "ingest-report":
        tokens = ["--offline", *tokens]
    return tokens


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_documented_run_sh_command_line_is_accepted_by_the_cli(doc: Path) -> None:
    parser = _parser()
    rejected: list[str] = []
    for line in _run_sh_lines(doc):
        tokens = _cli_args(line)
        command = tokens[1] if tokens[0] == "--offline" else tokens[0]
        if command not in CLI_COMMANDS:
            continue
        try:
            parser.parse_args(tokens)
        except SystemExit:
            rejected.append(line)
    assert not rejected, rejected


def _repo_paths(doc: Path) -> set[str]:
    found: set[str] = set()
    for span in SPAN.findall(_text(doc)):
        if re.search(r"[\s<>*{}$=|:]", span) or "/" not in span:
            continue
        if re.search(r"\.[a-z0-9]{1,5}$", span) or span.endswith("/"):
            found.add(span)
    return found


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_file_path_named_in_the_docs_exists(doc: Path) -> None:
    missing = sorted(
        p
        for p in _repo_paths(doc)
        if not any(p.rstrip("/").startswith(g) for g in GENERATED)
        and not (ROOT / p).exists()
        and not (doc.parent / p).exists()
        and not (ROOT / "src" / "kg_poc" / p).exists()
    )
    assert not missing, missing


def _gate_names() -> set[str]:
    return set(re.findall(r'^    name = "([a-z-]+)"', (ROOT / "src/kg_poc/release/checks.py").read_text(), re.M))


def test_the_readme_lists_exactly_the_gates_the_code_has() -> None:
    readme = project_text()
    section = readme[readme.index("| Gate | Blocking | Checks |") :].split("\n\n", 1)[0]
    documented = set(re.findall(r"^\| `([a-z-]+)` \|", section, re.M))
    assert documented == _gate_names()


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_gate_names_in_the_docs_are_real_gates(doc: Path) -> None:
    gates = _gate_names()
    unknown = sorted(
        {
            s
            for s in SPAN.findall(_text(doc))
            if re.fullmatch(r"[a-z]+(-[a-z]+)+", s)
            and s.split("-")[-1] in {"coverage", "queue", "integrity", "alignment", "visibility", "questions"}
            and s not in gates
        }
    )
    assert not unknown, unknown


def test_the_readme_documents_every_answer_status_and_the_docs_name_no_other() -> None:
    statuses = {s.value for s in AnswerStatus}
    readme = project_text()
    assert not [s for s in statuses if f"| `{s}` |" not in readme]
    for doc in DOCS:
        named = {
            s
            for s in SPAN.findall(_text(doc))
            if re.fullmatch(r"[a-z]+(_[a-z]+)+", s)
            and s.split("_")[0] in {"needs", "ambiguous", "unknown", "no", "evidence", "unsupported"}
        }
        assert named <= statuses, (doc.name, named - statuses)


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_setting_named_in_the_docs_is_a_real_setting(doc: Path) -> None:
    sources = "".join(
        p.read_text(encoding="utf-8")
        for p in [
            ROOT / "run.sh",
            ROOT / "docker-compose.yml",
            ROOT / ".env.example",
            *sorted((ROOT / "src").rglob("*.py")),
        ]
    )
    named = set(re.findall(r"`((?:NEO4J|KG|COMPOSE)_[A-Z0-9_]+)`", _text(doc)))
    assert not sorted(n for n in named if n not in sources)


def _layout_names() -> list[str]:
    readme = project_text()
    block = readme[readme.index("kg-neo4j-poc/\n  run.sh") :].split("```", 1)[0]
    names: list[str] = []
    for line in block.splitlines()[1:]:
        if len(line) - len(line.lstrip()) > 20:  # a wrapped description, not an entry
            continue
        left = re.split(r"\s{2,}", line.strip(), maxsplit=1)[0]
        if " " in left and ", " not in left:
            left = left.split()[0]
        names.extend(n.strip().rstrip("/") for n in left.split(", ") if n.strip())
    return names


def test_every_name_in_the_readme_project_layout_exists_in_the_repo() -> None:
    skip = {".git", ".venv", "node_modules"}
    everything = [p for p in ROOT.rglob("*") if not skip & set(p.relative_to(ROOT).parts)]
    basenames = {p.name for p in everything}
    names = _layout_names()
    assert len(names) > 20
    missing = sorted(n for n in names if n not in {"backups"} and not (ROOT / n).exists() and n not in basenames)
    assert not missing, missing


def test_the_project_layout_names_every_script_and_every_docs_page() -> None:
    text = project_text()
    layout = text[text.index("## Project layout") :].split("\n## ", 1)[0]
    scripts = sorted(p.name for p in (ROOT / "scripts").iterdir() if p.suffix in {".py", ".sh"})
    pages = sorted(
        p.name for p in (ROOT / "docs").iterdir() if p.suffix == ".md" or (p.is_dir() and p.name != "images")
    )
    missing = [n for n in [*scripts, *pages] if not re.search(rf"(?<![\w/]){re.escape(n)}(?![\w])", layout)]
    assert not missing, f"name these in the Project layout of docs/reference.md: {missing}"


def test_the_test_counts_and_manual_counts_in_the_layout_match_the_repo() -> None:
    layout = project_text()
    unit = re.search(r"(\d+) passed", json.loads((ROOT / "results/summary.json").read_text())["unit"])
    integration = re.search(r"(\d+) passed", json.loads((ROOT / "results/summary.json").read_text())["integration"])
    assert unit is not None
    assert integration is not None
    assert f"{unit.group(1)} tests, no Docker" in layout
    assert f"{integration.group(1)} tests against neo4j-test" in layout
    assert sorted(p.suffix for p in (ROOT / "data/datasets/v1/manuals").iterdir()) == [".md", ".md", ".pdf", ".png"]


def test_every_error_message_in_the_troubleshooting_table_exists_in_the_code() -> None:
    readme = project_text()
    table = readme[readme.index("| Symptom | Fix |") :].split("\n\n", 1)[0]
    source = "".join(p.read_text(encoding="utf-8") for p in [ROOT / "run.sh", *sorted((ROOT / "src").rglob("*.py"))])
    missing: list[str] = []
    for row in table.splitlines()[2:]:
        symptom = row.split("|")[1].strip()
        match = re.fullmatch(r"`([^`]+)`", symptom)
        if not match:
            continue
        text = re.split(r" \.\.\.|<| at \.\.\.|\(AuthError\)", match.group(1))[0].strip()
        text = text.removeprefix("error: ").strip()
        if text.startswith("./run.sh") or " " not in text:
            continue
        probe = text.replace("17687", "").replace("'kg-neo4j-poc'", "'$COMPOSE_PROJECT_NAME'").strip()
        probe = re.sub(r"^port\s*", "", probe)
        if not any(part and part in source for part in [probe, probe.replace("'kg-neo4j-poc'", "")]):
            missing.append(text)
    assert not missing, missing


def test_the_output_blocks_in_the_readme_are_real_saved_output() -> None:
    saved = (ROOT / "results/sample-demo-output.txt").read_text(encoding="utf-8") + "".join(
        p.read_text(encoding="utf-8") for p in sorted((ROOT / "results/walkthrough").glob("*.txt"))
    )
    starts = (
        "Q: ", "Status: ", "Supported findings:", "Passages:", "  - ", "release R", "  graph artifact",
        "  passage artifact", "  documents ", "  counts ", "  validation:", "    [PASS]", "    [FAIL]",
        "  activated", "  NOT activated", "documents read", "  reader ", "unsupported (", "held for review",
        "warnings:", "Note: ", "Unchecked: ",
    )  # fmt: skip
    stale: list[str] = []
    for lang, body in FENCE.findall(project_text()):
        if lang != "text" or ("Status:" not in body and "validation:" not in body):
            continue
        stale.extend(line for line in body.splitlines() if line.startswith(starts) and line not in saved)
    assert not stale, stale[:5]


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_class_and_constant_named_in_the_docs_exists_in_the_code(doc: Path) -> None:
    code = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "src").rglob("*.py")))
    code += "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").rglob("*.py")))
    named: set[str] = set()
    for span in SPAN.findall(_text(doc)):
        if re.fullmatch(r"[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+", span) or re.fullmatch(
            r"[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+", span
        ):
            named.add(span)
        elif m := re.fullmatch(r"([A-Za-z_]\w*)\(.*\)", span):
            named.add(m.group(1))
    # Words that are not identifiers from this repository: Neo4j labels and release ids.
    ignore = {
        "UseInstruction",
        "ActivePointer",
        "GraphArtifact",
        "PassageArtifact",
        "ReleaseEvent",
        "JetBrains",
        "GitHub",
    }
    ignore |= {"NEO4J_URI", "KG_LOG_LEVEL"}
    scripts = _text(ROOT / "run.sh") + _text(ROOT / "docker-compose.yml")
    missing = sorted(n for n in named - ignore if n not in code and n not in scripts)
    assert not missing, missing


def test_the_keyword_arguments_in_the_readme_extension_recipes_exist() -> None:
    import inspect

    from kg_poc.composition import PASSAGE_STORES, build_app
    from kg_poc.ingest.validate import DEFAULT_RULES, ContractValidator
    from kg_poc.wiring.v1 import DEFAULT_READERS, build_pipeline

    recipes = project_text()
    build_app_params = set(inspect.signature(build_app).parameters)
    build_pipeline_params = set(inspect.signature(build_pipeline).parameters)
    for call, params in (("build_app", build_app_params), ("build_pipeline", build_pipeline_params)):
        used = set(re.findall(rf"{call}\([^`]*?\b(\w+)=", recipes))
        assert used <= params, (call, used - params)
    assert "rules" in inspect.signature(ContractValidator).parameters
    assert PASSAGE_STORES
    assert DEFAULT_READERS
    assert DEFAULT_RULES


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_citation_in_the_docs_appears_in_a_saved_real_output(doc: Path) -> None:
    saved = "".join(
        p.read_text(encoding="utf-8")
        for folder in (ROOT / "results", ROOT / "examples" / "walkthrough" / "output")
        for p in sorted(folder.rglob("*.txt"))
        if "verify" not in p.parts
    )
    cited = set(re.findall(r"MAN-\d+@\d+ p\.\d+ \([^)]*\)", _text(doc)))
    assert not sorted(c for c in cited if c not in saved)
