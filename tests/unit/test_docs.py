"""The documentation stays true: links resolve, commands exist, named tests exist, settings are documented."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *sorted((ROOT / "docs").glob("*.md"))]
LINK = re.compile(
    r"(?<!\!)\[[^\]]*\]\(([^)\s]+)\)"
    r"|<img [^>]*src=\"([^\"]+)\""
    r"|<source [^>]*srcset=\"([^\"]+)\""
    r"|<a [^>]*href=\"([^\"]+)\""
    r"|!\[[^\]]*\]\(([^)\s]+)\)"
)
MERMAID_TYPES = ("sequenceDiagram", "stateDiagram-v2", "flowchart", "erDiagram", "classDiagram", "gantt")


def _slug(heading: str) -> str:
    text = re.sub(r"`", "", heading.strip().lower())
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s", "-", text)


def _anchors(path: Path) -> set[str]:
    in_fence = False
    found: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and (m := re.match(r"^#{1,6}\s+(.*)$", line)):
            found.add(_slug(m.group(1)))
    return found


def _links(path: Path) -> list[str]:
    return [next(g for g in m.groups() if g) for m in LINK.finditer(path.read_text(encoding="utf-8"))]


def _commands() -> set[str]:
    script = (ROOT / "run.sh").read_text(encoding="utf-8")
    block = script[script.index('case "$cmd" in') :]
    labels = re.findall(r"^  ([a-z][a-z|-]*)\)", block, flags=re.MULTILINE)
    return {name for label in labels for name in label.split("|")}


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.name)
def test_every_relative_link_and_image_resolves(doc: Path) -> None:
    broken: list[str] = []
    for link in _links(doc):
        if re.match(r"^(https?:|mailto:)", link):
            continue
        target, _, anchor = link.partition("#")
        path = doc if not target else (doc.parent / target).resolve()
        missing_anchor = bool(anchor) and path.suffix == ".md" and anchor not in _anchors(path)
        if not path.exists() or missing_anchor:
            broken.append(link)
    assert not broken, broken


def test_every_run_sh_command_in_the_docs_exists() -> None:
    known = _commands()
    unknown: dict[str, set[str]] = {}
    for doc in DOCS:
        for m in re.finditer(r"\./run\.sh ([a-z][a-z-]*)", doc.read_text(encoding="utf-8")):
            if m.group(1) not in known:
                unknown.setdefault(doc.name, set()).add(m.group(1))
    assert not unknown, unknown


def test_every_command_is_in_the_readme_and_in_help() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    help_text = subprocess.run(  # noqa: S603 - the repository's own script
        [str(ROOT / "run.sh"), "help"], capture_output=True, text=True, check=True
    ).stdout
    missing = {c for c in _commands() - {"help", "-h", "--help"} if f"./run.sh {c}" not in readme or c not in help_text}
    assert not missing, missing


def test_tests_named_in_the_docs_exist() -> None:
    names = {
        m.group(1) for f in (ROOT / "tests").rglob("test_*.py") for m in re.finditer(r"def (test_\w+)", f.read_text())
    }
    files = {f.name for f in (ROOT / "tests").rglob("*.py")}
    missing: list[str] = []
    for doc in DOCS:
        for m in re.finditer(r"`(test_\w+(?:\.py)?)`", doc.read_text(encoding="utf-8")):
            name = m.group(1)
            if name not in names and name not in files:
                missing.append(f"{doc.name}: {name}")
    assert not missing, missing


def test_every_setting_in_env_example_is_read_by_the_code_and_documented() -> None:
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    settings = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]+)=", example, flags=re.MULTILINE))
    sources = "".join(
        p.read_text(encoding="utf-8")
        for p in [
            ROOT / "run.sh",
            ROOT / "docker-compose.yml",
            *sorted((ROOT / "src").rglob("*.py")),
            *sorted((ROOT / "tests").rglob("*.py")),
        ]
    )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert settings, "no settings found in .env.example"
    unused = sorted(s for s in settings if s not in sources)
    undocumented = sorted(s for s in settings if s not in readme)
    assert not unused, f"in .env.example but read nowhere: {unused}"
    assert not undocumented, f"in .env.example but not in the README Configuration table: {undocumented}"


def test_no_hosted_automation_and_no_em_dashes() -> None:
    assert not (ROOT / ".github" / "workflows").exists()
    offenders = [
        str(p.relative_to(ROOT))
        for p in [*DOCS, ROOT / "run.sh", ROOT / ".env.example", *sorted((ROOT / "src").rglob("*.py"))]
        if "\u2014" in p.read_text(encoding="utf-8")
    ]
    assert not offenders, offenders


def _text() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in DOCS)


def test_every_image_in_docs_images_is_used() -> None:
    text = _text()
    unused = sorted(
        p.name
        for p in (ROOT / "docs" / "images").glob("*.svg")
        if p.stem not in text and f"images/{p.name}" not in text
    )
    assert not unused, f"images no document mentions: {unused}"
    for svg in (ROOT / "docs" / "images").glob("*.svg"):
        assert svg.with_suffix(".png").exists(), f"{svg.name} has no 2x PNG beside it"


def test_figures_with_a_dark_variant_are_offered_through_picture() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for dark in sorted((ROOT / "docs" / "images").glob("*-dark.svg")):
        light = dark.name.replace("-dark", "-light")
        assert f'srcset="docs/images/{dark.name}"' in readme or f'srcset="images/{dark.name}"' in readme
        assert light in readme or light in (ROOT / "docs" / "use-case.md").read_text(encoding="utf-8"), light


def test_mermaid_blocks_start_with_a_known_diagram_type() -> None:
    blocks = [b for doc in DOCS for b in re.findall(r"```mermaid\n(.*?)```", doc.read_text(encoding="utf-8"), re.S)]
    assert len(blocks) >= 3
    for block in blocks:
        first = next(line for line in block.splitlines() if line.strip() and not line.startswith("%%"))
        assert first.startswith(MERMAID_TYPES), first
        init = " ".join(line for line in block.splitlines() if line.startswith("%%{init"))
        assert "theme" not in init, "let GitHub theme the diagram for light and dark (layout settings are fine)"


def test_the_findings_tables_in_the_readme_are_the_generated_ones() -> None:
    generated = (ROOT / "results" / "findings.md").read_text(encoding="utf-8").split("\n\n", 1)[1].strip()
    assert generated in (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_readme_badges_match_the_saved_results() -> None:
    import json

    summary = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    unit = int(re.match(r"(\d+) passed", summary["unit"]).group(1))  # type: ignore[union-attr]
    integration = int(re.match(r"(\d+) passed", summary["integration"]).group(1))  # type: ignore[union-attr]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"tests-{unit}_unit_%2B_{integration}_integration" in readme


def test_vendored_icons_and_fonts_ship_with_their_licenses() -> None:
    vendor = ROOT / "assets" / "vendor"
    assert "MIT License" in (vendor / "tabler-icons" / "LICENSE").read_text(encoding="utf-8")
    for name in ("LICENSE-inter.txt", "LICENSE-jetbrains-mono.txt"):
        assert "SIL OPEN FONT LICENSE" in (vendor / "fonts" / name).read_text(encoding="utf-8").upper()
    assert (vendor / "README.md").exists()


def test_committed_figures_match_what_the_generators_draw() -> None:
    """Redrawing gives the same SVG, so the scripts stay reproducible."""
    import json
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from render_release_graph import _build
        from visuals import figures
        from visuals.theme import THEMES
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    images = ROOT / "docs" / "images"
    graph = json.loads((ROOT / "results" / "r0001-convection-graph.json").read_text(encoding="utf-8"))
    for palette in THEMES:
        for name, build in (("use-case", figures.use_case), ("architecture", figures.architecture)):
            assert (images / f"{name}-{palette.name}.svg").read_text(encoding="utf-8") == build(palette).svg(), name
        assert (images / f"release-graph-{palette.name}.svg").read_text(encoding="utf-8") == _build(
            graph, palette
        ).svg()
    assert (images / "logo.svg").read_text(encoding="utf-8") == figures.logo().svg()
    assert (images / "social-preview.svg").read_text(encoding="utf-8") == figures.social_preview().svg()
