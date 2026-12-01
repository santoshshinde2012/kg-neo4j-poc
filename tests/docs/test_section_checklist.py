"""Every section of every workflow document is complete, and every Neo4j Browser view has its picture, query and count.

The checklist itself is in scripts/section_checklist.py, which also prints it as a table:
`uv run python scripts/section_checklist.py`.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import browser_style
import flow_steps
import flow_views
import section_checklist

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
FLOW_BROWSER = ROOT / "scripts" / "capture_flow_browser.py"
ONE_PDF_BROWSER = ROOT / "scripts" / "capture_one_pdf_browser.py"
WALKTHROUGH_BROWSER = ROOT / "scripts" / "capture_walkthrough_browser.py"
QUERY = re.compile(r'_query\("([\w-]+)"\)')


def _all_docs() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in [ROOT / "README.md", *sorted(DOCS.rglob("*.md"))])


def test_every_section_of_every_workflow_document_is_complete() -> None:
    sections = section_checklist.all_sections()
    assert len(sections) == 7 + 1 + 7 + 33 + 13 + 11 + 9 + 10 + 1 + 1, (
        "stages, index, guides, one-PDF, walkthroughs, README, checklist"
    )
    incomplete = {s.name: s.missing for s in sections if s.missing}
    assert not incomplete, incomplete


def test_the_checklist_covers_all_seven_items_for_every_section() -> None:
    for section in section_checklist.all_sections():
        assert set(section.status) == set(section_checklist.ITEMS), section.name
    table = section_checklist.table(section_checklist.all_sections())
    assert table.count("\n") == 93 + 1


def test_a_section_without_a_view_says_so_and_a_section_with_a_view_shows_it() -> None:
    steps = {(p.folder, p.slug) for p in flow_steps.pages()}
    assert set(flow_views.VIEWS) | set(flow_views.NOT_IN_THE_GRAPH) == steps
    assert not set(flow_views.VIEWS) & set(flow_views.NOT_IN_THE_GRAPH)
    assert len(flow_views.VIEWS) == 13
    for sections in (section_checklist.flow_steps(), section_checklist.one_pdf()):
        shown = [s for s in sections if s.status["graph"] == section_checklist.DONE]
        not_applicable = [s for s in sections if s.status["graph"] == section_checklist.NA]
        assert shown, "some section shows a view"
        assert not_applicable, "some section does not touch the graph"
    one_pdf = {s.name.split(":")[0]: s.status["graph"] for s in section_checklist.one_pdf()}
    assert {k for k, v in one_pdf.items() if v == section_checklist.NA} == {f"one-pdf stage {n}" for n in (1, 2, 3, 12)}


def test_the_stage_guides_and_the_readme_are_what_the_generator_writes() -> None:
    assert flow_steps.main(["--check"]) == 0, "run scripts/flow_steps.py"


def _themed_shots(script: Path) -> set[str]:
    """The names of the shots that the script draws for both themes, read from its source."""
    names = set()
    for node in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and ast.unparse(node.func) in {"wb.Shot", "Shot"}:
            themed = any(k.arg == "themed" and ast.unparse(k.value) == "True" for k in node.keywords)
            if themed and isinstance(node.args[0], ast.Constant):
                names.add(str(node.args[0].value))
    return names


def _flow_shots() -> set[str]:
    return _themed_shots(FLOW_BROWSER)


def _one_pdf_shots() -> set[str]:
    return _themed_shots(ONE_PDF_BROWSER)


def _walkthrough_shots() -> set[str]:
    return _themed_shots(WALKTHROUGH_BROWSER)


def test_every_view_has_a_light_and_a_dark_screenshot_that_a_document_shows() -> None:
    text = _all_docs()
    expected = {
        *(f"docs/images/flow/{n}" for n in _flow_shots()),
        *(f"docs/images/one-pdf/{n}" for n in _one_pdf_shots()),
        *(f"docs/images/walkthrough/{n}" for n in _walkthrough_shots()),
    }
    assert len(expected) == len(_flow_shots()) + len(_one_pdf_shots()) + len(_walkthrough_shots())
    for base in sorted(expected):
        folder, name = base.rsplit("/", 1)
        for theme in ("light", "dark"):
            assert (ROOT / f"{base}-{theme}.png").is_file(), f"{name}-{theme}.png was not captured"
            assert f"images/{folder.rsplit('/', 1)[1]}/{name}-{theme}.png" in text, f"{name}-{theme}.png is not shown"


def test_no_old_unthemed_screenshot_is_left_behind() -> None:
    shots = {*(f"flow/{n}" for n in _flow_shots()), *(f"one-pdf/{n}" for n in _one_pdf_shots())}
    for path in (DOCS / "images" / "flow").glob("*.png"):
        assert path.name.removesuffix(".png").removesuffix("-light").removesuffix("-dark") in {
            s.split("/")[1] for s in shots if s.startswith("flow/")
        }, f"{path.name} is not a screenshot of any view"
    for path in (DOCS / "images" / "one-pdf").glob("one-pdf-*-light.png"):
        name = path.name.removesuffix("-light.png")
        figure = (DOCS / "images" / "one-pdf" / f"{name}-light.svg").is_file()
        assert figure or f"one-pdf/{name}" in shots, f"{path.name} is neither a figure nor a screenshot of a view"


def test_no_unthemed_browser_screenshot_is_left_in_the_walkthrough_images() -> None:
    shots = _walkthrough_shots()
    for path in (DOCS / "images" / "walkthrough").glob("browser-*.png"):
        name = path.name.removesuffix(".png").removesuffix("-light").removesuffix("-dark")
        assert name in shots, f"{path.name} is not a screenshot of any view"
        assert path.name != f"{name}.png", f"{path.name} has no theme"


def test_every_view_query_exists_is_drawn_by_a_screenshot_and_is_named_in_the_views_guide() -> None:
    guide = (DOCS / "graph-views.md").read_text(encoding="utf-8")
    for browser, folder in ((FLOW_BROWSER, "flow"), (ONE_PDF_BROWSER, "one-pdf"), (WALKTHROUGH_BROWSER, "walkthrough")):
        used = set(QUERY.findall(browser.read_text("utf-8")))
        on_disk = {p.stem for p in (ROOT / "examples" / folder / "queries").glob("view-*.cypher")}
        assert used >= on_disk, f"{folder}: a view query no screenshot draws: {sorted(on_disk - used)}"
        for name in used:
            if name.startswith("view-"):
                assert (ROOT / "examples" / folder / "queries" / f"{name}.cypher").is_file(), name
                assert f"examples/{folder}/queries/{name}.cypher" in guide, f"{name} is not in the views guide"
    for shot in sorted(_flow_shots() | _one_pdf_shots() | _walkthrough_shots()):
        assert f"{shot}-light.png" in guide, f"{shot} is not in the views guide"


def test_the_flow_views_table_matches_the_screenshot_script() -> None:
    assert {v.name for v in flow_views.VIEWS.values()} == _flow_shots()
    assert {v.query for v in flow_views.VIEWS.values()} == {
        f"view-{n}" for n in re.findall(r'_query\("view-([\w-]+)"\)', FLOW_BROWSER.read_text("utf-8"))
    }


def test_the_browser_style_files_are_present_and_are_what_the_style_table_writes() -> None:
    for name, (styles, relations) in browser_style.FILES.items():
        path = ROOT / "examples" / "neo4j-browser" / name
        assert path.is_file(), name
        assert path.read_text(encoding="utf-8") == browser_style.grass_text(styles, relations), f"run {name}"
    assert set(browser_style.FILES) == {p.name for p in (ROOT / "examples" / "neo4j-browser").glob("*.grass")}


def test_the_legend_names_every_label_of_the_style() -> None:
    guide = (DOCS / "graph-views.md").read_text(encoding="utf-8")
    for label in browser_style.DOCUMENT_STYLES:
        assert f"| `{label}` |" in guide, label
    for label in browser_style.RELEASE_STYLES:
        assert f"`{label}`" in guide, label


def test_the_whole_graph_is_near_the_top_of_the_readme_and_the_one_pdf_page() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    page = (DOCS / "one-pdf-journey.md").read_text(encoding="utf-8")
    assert readme.index("one-pdf-whole-graph-light.png") < readme.index("### 1. Business sources")
    first_stage = page.index("## Stage 1:")
    assert page.index("one-pdf-whole-graph-light.png") < first_stage
    assert page.index("## The inserted graph at a glance") < page.index("## The journey at a glance")


def test_the_checklist_fails_on_a_section_that_is_incomplete() -> None:
    base = ROOT / "docs"
    queries = ("examples/flow/queries",)
    assert section_checklist._view_block("A section with text only.", base, queries) == "no picture of the graph"
    assert section_checklist._view_block("Not applicable: it writes nothing.", base, queries) == section_checklist.NA
    pic = (
        '<picture><source media="(prefers-color-scheme: dark)" srcset="images/flow/flow-lexical-graph-dark.png">'
        '<img src="images/flow/flow-lexical-graph-light.png" alt="x"></picture>'
    )
    assert section_checklist._view_block(pic, base, queries) == "no query file that exists"
    with_query = f"{pic}\n`examples/flow/queries/view-lexical.cypher`\n"
    assert section_checklist._view_block(with_query, base, queries) == "no count of nodes and relationships"
    gone = pic.replace("lexical-graph", "no-such-view")
    assert "does not exist" in section_checklist._view_block(gone, base, queries)
    assert section_checklist._links("Previous: [a](#x)", {"x"}, base) == "no Next link"
    assert section_checklist._links("Previous: [a](#x) Next: [b](#y)", {"x"}, base) == "Next link #y leads nowhere"
    assert section_checklist._diagram("no figure here", base, "flow-x") == "no picture of flow-x-light.svg"


def test_the_walkthrough_steps_show_a_view_or_link_to_one_or_say_why_not() -> None:
    graph = {s.name: s.status["graph"] for s in section_checklist.walkthrough()}
    shown = {n for n, v in graph.items() if v == section_checklist.DONE}
    assert shown == {f"walkthrough step {n}: {t}" for n, t in _walkthrough_titles((5, 6, 7, 9, 10))}
    assert {n for n, v in graph.items() if v == section_checklist.NA} == {
        f"walkthrough step {n}: {t}" for n, t in _walkthrough_titles((1, 2, 3, 4, 8, 11))
    }
    document = {s.name.split(":")[0]: s.status["graph"] for s in section_checklist.document_walkthrough()}
    assert {k for k, v in document.items() if v == section_checklist.DONE} == {
        f"document walkthrough step {n}" for n in (2, 3, 9)
    }
    assert {k for k, v in document.items() if v == section_checklist.NA} == {
        f"document walkthrough step {n}" for n in (1, 4, 5, 6, 7, 8)
    }


def test_the_sign_in_walkthrough_steps_say_why_they_show_no_view() -> None:
    graph = {s.name.split(":")[0]: s.status["graph"] for s in section_checklist.sign_in_walkthrough()}
    assert graph == {f"sign-in walkthrough step {n}": section_checklist.NA for n in range(1, 11)}


def _walkthrough_titles(numbers: tuple[int, ...]) -> list[tuple[int, str]]:
    names = {
        int(s.name.split(":")[0].rsplit(" ", 1)[1]): s.name.split(": ", 1)[1] for s in section_checklist.walkthrough()
    }
    return [(n, names[n]) for n in numbers]


def test_a_step_listed_as_not_applicable_really_lacks_it_and_every_reason_is_used() -> None:
    sections = section_checklist.walkthrough()
    for n, items in section_checklist.WALKTHROUGH_NA.items():
        for item, reason in items.items():
            assert sections[n - 1].status[item] == section_checklist.NA, f"step {n} {item}"
            assert reason
    na = {(s, i) for s in range(1, 12) for i in ("command", "output", "diagram") if sections[s - 1].status[i] == "n/a"}
    assert na == {(n, i) for n, items in section_checklist.WALKTHROUGH_NA.items() for i in items}


def test_the_release_section_count_is_the_saved_count_of_its_query() -> None:
    counts = (ROOT / "examples" / "walkthrough" / "output" / "view-counts-full-graph.txt").read_text("utf-8")
    nodes = re.search(r"Nodes drawn: (\d+)", counts)
    rels = re.search(r"Relationships drawn: (\d+)", counts)
    assert nodes
    assert rels
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"draws {nodes[1]} nodes and {rels[1]} relationships" in readme
    assert section_checklist.release_section()[0].status["graph"] == section_checklist.DONE


def test_the_checklist_fails_on_a_reuse_link_to_a_section_without_a_view() -> None:
    base = ROOT / "docs"
    body = "**In the graph.** Drawn in [x](#nowhere)."
    assert section_checklist._graph_or_reuse(body, base, {"somewhere"}) == "#nowhere does not show a view"
    assert section_checklist._graph_or_reuse(body, base, {"nowhere"}) == section_checklist.DONE
    assert section_checklist._item(True, "output", {"output": "x"}, "no") == "listed as n/a but present (x)"
    assert section_checklist._item(False, "output", {}, "no real output") == "no real output"
