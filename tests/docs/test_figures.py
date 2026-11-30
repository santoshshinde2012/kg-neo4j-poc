"""The figures are drawn by code, come in light and dark, use one icon per concept and tell the truth."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import render_release_graph
from kg_poc.composition import App
from kg_poc.domain.answers import AnswerStatus
from kg_poc.release.faults import StaleTemperatureFault
from visuals import concepts, diagrams, figures, icons, model_figures, output, release_figures
from visuals.theme import LIGHT, THEMES

ROOT = Path(__file__).resolve().parents[2]

IMAGES = ROOT / "docs" / "images"
DOCS = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *sorted((ROOT / "docs").rglob("*.md"))]
PICTURE = re.compile(
    r'<picture>\s*<source media="\(prefers-color-scheme: dark\)" srcset="(?P<dark>[^"]+)">\s*'
    r'<img src="(?P<light>[^"]+-light\.svg)" alt="(?P<alt>[^"]*)" width="(?P<width>\d+)">\s*</picture>'
)
IMG = re.compile(r"<img [^>]*>")
GRAPHS = {
    "release-graph": ROOT / "results" / "r0001-convection-graph.json",
    "sample-graph": ROOT / "results" / "walkthrough" / "sample-graph.json",
}
OUTPUT = ROOT / "examples" / "walkthrough" / "output"


def _themed_names() -> list[str]:
    return sorted({p.name.removesuffix("-light.svg") for p in IMAGES.rglob("*-light.svg")})


def _pictures() -> list[tuple[Path, re.Match[str]]]:
    return [(doc, m) for doc in DOCS for m in PICTURE.finditer(doc.read_text(encoding="utf-8"))]


def test_every_picture_has_a_light_and_a_dark_svg_with_a_2x_png_and_alt_text() -> None:
    pictures = _pictures()
    assert len(pictures) >= 20
    for doc, m in pictures:
        light, dark = (doc.parent / m["light"]).resolve(), (doc.parent / m["dark"]).resolve()
        assert light.name.endswith("-light.svg"), (doc.name, m["light"])
        assert dark.name == light.name.replace("-light", "-dark"), (doc.name, m["dark"])
        for path in (light, dark, light.with_suffix(".png"), dark.with_suffix(".png")):
            assert path.is_file(), f"{doc.name} uses {path.name}, which does not exist"
        assert len(m["alt"]) > 40, f"{doc.name}: alt text for {light.name} should describe the figure"


def test_every_themed_figure_on_disk_is_shown_and_every_img_tag_is_inside_a_picture() -> None:
    shown = {Path(m["light"]).name for _, m in _pictures()}
    for name in _themed_names():
        assert f"{name}-light.svg" in shown, f"{name} is drawn but no document shows it through <picture>"
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        inside = len(PICTURE.findall(text))
        themed_imgs = [tag for tag in IMG.findall(text) if "-light.svg" in tag or "-dark.svg" in tag]
        assert len(themed_imgs) == inside, f"{doc.name}: a themed image is used outside <picture>"


def test_single_images_have_a_png_and_are_used_with_alt_text() -> None:
    for doc in DOCS:
        for tag in IMG.findall(doc.read_text(encoding="utf-8")):
            alt = re.search(r'alt="([^"]+)"', tag)
            src = re.search(r'src="([^"]+)"', tag)
            assert alt is not None, (doc.name, tag)
            assert src is not None, (doc.name, tag)
            if src.group(1).startswith("http"):
                continue
            path = (doc.parent / src.group(1)).resolve()
            assert path.is_file(), (doc.name, src.group(1))
            if path.suffix == ".svg":
                assert path.with_suffix(".png").is_file(), path.name


def test_every_concept_has_its_own_icon_and_every_icon_is_used() -> None:
    names = list(concepts.CONCEPTS.values())
    dupes = sorted({n for n in names if names.count(n) > 1})
    assert not dupes, f"one icon must mean one concept, but {dupes} is used for more than one"
    vendored = {p.stem for p in (ROOT / "assets" / "vendor" / "tabler-icons").glob("*.svg")}
    assert set(names) <= vendored, sorted(set(names) - vendored)
    assert vendored <= set(names), f"vendored but unused: {sorted(vendored - set(names))}"
    for name in names:
        assert icons.glyph(name, 0, 0, 16, "#000", 2)


def test_every_concept_is_used_by_a_figure() -> None:
    source = "\n".join(
        p.read_text(encoding="utf-8")
        for p in [*(ROOT / "scripts" / "visuals").glob("*.py"), ROOT / "scripts" / "render_release_graph.py"]
        if p.name != "concepts.py"
    )
    unused = [key for key in concepts.CONCEPTS if f'"{key}"' not in source]
    assert not unused, f"concepts no figure uses: {unused}"


def test_committed_figures_are_what_the_generators_draw() -> None:
    for palette in THEMES:
        themed = {"use-case": figures.use_case, "architecture": figures.architecture, **diagrams.FIGURES}
        for name, build in themed.items():
            committed = (output.folder_for(name, IMAGES) / f"{name}-{palette.name}.svg").read_text(encoding="utf-8")
            assert committed == build(palette).svg(), f"{name}-{palette.name}.svg is out of date"
        for name, path in GRAPHS.items():
            data = json.loads(path.read_text(encoding="utf-8"))
            committed = (output.folder_for(name, IMAGES) / f"{name}-{palette.name}.svg").read_text(encoding="utf-8")
            assert committed == render_release_graph._build(data, palette).svg(), name
    assert (IMAGES / "logo.svg").read_text(encoding="utf-8") == figures.logo().svg()
    assert (IMAGES / "social-preview.svg").read_text(encoding="utf-8") == figures.social_preview().svg()


def test_no_figure_has_a_title_and_every_figure_has_a_description() -> None:
    for name, build in diagrams.FIGURES.items():
        svg = build(LIGHT).svg()
        assert "<title" not in svg, name
        assert "<text" not in svg, f"{name}: text must be outlined into paths"
        assert re.search(r'role="img" aria-label="[^"]{40,}"', svg), name


def test_the_status_figure_shows_exactly_the_real_answer_statuses() -> None:
    """The cards take their labels from the enum, so a renamed or added status changes (or breaks) the figure."""
    assert set(model_figures.STATUS_ICONS) == set(AnswerStatus)
    assert len(set(model_figures.STATUS_ICONS.values())) == len(AnswerStatus)


def test_the_gate_figure_lists_the_real_gates_in_order_with_the_real_blocking_flags(memory_app: App) -> None:
    result = memory_app.releases.publish(ROOT / "examples" / "walkthrough" / "toaster-v1")
    real = [(r.name, r.blocking) for r in result.validation.results]
    drawn = [(label.lower().replace(" ", "-"), blocking) for label, _, blocking in release_figures.GATES]
    assert drawn == real


def test_the_release_story_failing_gates_are_the_ones_the_stale_fault_fails(memory_app: App) -> None:
    v1, v2 = (ROOT / "examples" / "walkthrough" / name for name in ("toaster-v1", "toaster-v2"))
    memory_app.releases.publish(v1)
    bad = memory_app.releases.publish(v2, [StaleTemperatureFault("TO-100", "200")])
    names = [r.name for r in bad.validation.results]
    failing = frozenset(i for i, r in enumerate(bad.validation.results) if not r.passed)
    story = release_figures._story("R0001", "R0002", "R0003", "200 °C", "180 °C")
    assert story[1].failing == failing, [names[i] for i in failing]
    assert not bad.activated
    assert [s.release for s in story] == ["R0001", "R0002", "R0003", "R0001"]


@pytest.mark.parametrize("name", ["sample-graph", "release-graph"])
def test_graph_figures_are_drawn_from_a_saved_query_result_whose_edges_are_consistent(name: str) -> None:
    data = json.loads(GRAPHS[name].read_text(encoding="utf-8"))
    ids = {n["id"] for n in data["nodes"]}
    assert all(e["start"] in ids and e["end"] in ids for e in data["edges"])
    uses = {n["id"] for n in data["nodes"] if n["label"] == "UseInstruction"}
    for rel in ("FOR_APPLIANCE", "FOR_FOOD", "IN_MODE", "STATED_IN"):
        assert {e["start"] for e in data["edges"] if e["type"] == rel} == uses, rel


def test_the_sample_graph_equals_the_cypher_results_saved_for_the_walkthrough() -> None:
    data = json.loads(GRAPHS["sample-graph"].read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for line in (OUTPUT / "08-cypher-counts.txt").read_text(encoding="utf-8").splitlines()[1:]:
        label, n = (part.strip().strip('"') for part in line.split(", "))
        counts[label] = int(n)
    drawn: dict[str, int] = {}
    for node in data["nodes"]:
        drawn[node["label"]] = drawn.get(node["label"], 0) + 1
    for item in data["unlinked"]:
        drawn[item["label"]] = drawn.get(item["label"], 0) + 1
    assert drawn == counts
    relationships: dict[str, int] = {}
    for line in (OUTPUT / "10-cypher-relationships.txt").read_text(encoding="utf-8").splitlines()[1:]:
        _, rel, _, count = (part.strip().strip('"') for part in line.split(", "))
        relationships[rel] = int(count)
    edges: dict[str, int] = {}
    for e in data["edges"]:
        edges[e["type"]] = edges.get(e["type"], 0) + 1
    assert edges == relationships
    names = {n["name"] for n in data["nodes"]}
    for line in (OUTPUT / "09-cypher-facts.txt").read_text(encoding="utf-8").splitlines()[1:]:
        appliance, food, mode, temperature, accessory = (part.strip().strip('"') for part in line.split(", ")[:5])
        assert {appliance, food, mode, f"{temperature}, {accessory}"} <= names, line
