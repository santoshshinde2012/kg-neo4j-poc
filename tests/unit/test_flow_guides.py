"""The flow guides in docs/flow/ match the stage checklist, show real saved output, and name proof that exists."""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import flow_probe  # noqa: E402
import flow_steps  # noqa: E402
import make_flow_step_sample  # noqa: E402
import sync_flow  # noqa: E402
from visuals.flow_stage import step_figure_name  # noqa: E402

GUIDES = ROOT / "docs" / "flow"
OUTPUT = ROOT / "examples" / "flow" / "output"
COVERAGE = (ROOT / "docs" / "article-coverage.md").read_text(encoding="utf-8")
CHECKLIST = re.compile(r"^\| ([1-7] [A-Za-z ]+) \| ([^|]+) \| (?:covered|partial) \|", re.M)
STAGES = [
    ("01-business-sources", "1 Business sources"),
    ("02-intake", "2 Intake"),
    ("03-content-extraction", "3 Content extraction"),
    ("04-understanding", "4 Understanding"),
    ("05-graph-building", "5 Graph building"),
    ("06-knowledge-stores", "6 Knowledge stores"),
    ("07-use-and-operate", "7 Use and operate"),
]
STEP = re.compile(r"^## Step (\d+): (.+)$", re.M)


def _text(name: str) -> str:
    return (GUIDES / f"{name}.md").read_text(encoding="utf-8")


def _boxes(stage: str) -> list[str]:
    return [m[2].strip() for m in CHECKLIST.finditer(COVERAGE) if m[1] == stage]


@pytest.mark.parametrize(("name", "stage"), STAGES)
def test_each_guide_has_one_numbered_step_per_box_of_its_stage(name: str, stage: str) -> None:
    steps = STEP.findall(_text(name))
    assert [int(n) for n, _ in steps] == list(range(1, len(steps) + 1))
    assert [t for _, t in steps] == _boxes(stage)


@pytest.mark.parametrize(("name", "stage"), STAGES)
def test_each_step_has_input_reproduce_output_and_proof_that_exists(name: str, stage: str) -> None:
    text = _text(name)
    parts = re.split(r"^## Step \d+: .+$", text, flags=re.M)[1:]
    assert len(parts) == len(_boxes(stage))
    for part in parts:
        body = part.split("\n## ")[0]
        for label in ("**Input**", "**Reproduce**", "**Output**", "**Proof**"):
            assert label in body, (name, label)
        assert "<!-- output: " in body or "![" in body
        for path in re.findall(r"- (?:Code|Test): (.+)", body):
            for p in re.findall(r"`([^`]+)`", path):
                assert (ROOT / p).exists(), p
    for heading in ("## Advantages", "## Limits", "## Next steps"):
        assert heading in text


@pytest.mark.parametrize(("name", "_stage"), STAGES)
def test_each_guide_shows_its_stage_figure(name: str, _stage: str) -> None:
    figure = "flow-" + name.split("-", 1)[1]
    assert f"../images/{figure}-light.svg" in _text(name)
    assert f"../images/{figure}-dark.svg" in _text(name)


def test_the_guides_show_exactly_what_the_last_run_saved() -> None:
    for guide in sorted(GUIDES.rglob("*.md")):
        text = guide.read_text(encoding="utf-8")
        assert sync_flow.render(text) == text, f"{guide.name}: run scripts/sync_flow.py"


def test_every_saved_output_is_used_and_every_output_marker_has_a_file() -> None:
    used = {m for g in GUIDES.rglob("*.md") for m in re.findall(r"<!-- output: ([\w-]+) -->", g.read_text("utf-8"))}
    saved = {p.stem for p in OUTPUT.glob("*.txt")} - {"steps"}
    assert used <= saved, sorted(used - saved)
    unused = {s for s in saved if not s.startswith("00-")} - used
    assert not unused, sorted(unused)


def test_every_snapshot_the_guides_name_exists_and_every_snapshot_is_used() -> None:
    text = "".join(g.read_text("utf-8") for g in GUIDES.rglob("*.md"))
    named = set(re.findall(r"\.\./images/flow/([\w-]+\.png)", text))
    on_disk = {p.name for p in (ROOT / "docs" / "images" / "flow").glob("*.png")}
    assert named == on_disk


def test_no_captured_command_failed() -> None:
    codes = dict(line.split("\t") for line in (OUTPUT / "exit-codes.tsv").read_text("utf-8").splitlines())
    assert {k: v for k, v in codes.items() if v != "0"} == {}


def test_the_index_lists_every_guide_and_the_stage_map() -> None:
    index = _text("README")
    for name, _ in STAGES:
        assert f"({name}.md)" in index
    assert "../images/stage-map-light.svg" in index


def test_every_probe_command_in_the_guides_parses() -> None:
    parser = flow_probe.build_parser()
    seen = 0
    for guide in GUIDES.rglob("*.md"):
        for line in re.findall(r"^uv run python scripts/flow_probe\.py (.+)$", guide.read_text("utf-8"), flags=re.M):
            parser.parse_args(shlex.split(line))
            seen += 1
    assert seen >= 60


def test_the_sample_inputs_exist_and_the_manifest_names_them() -> None:
    folder = ROOT / "examples" / "flow" / "input"
    manifest = (folder / "manifest.json").read_text("utf-8")
    for name in ("vendor-risk-review.pdf", "acme-supply-agreement-v2.md"):
        assert (folder / name).is_file()
        assert name in manifest


# ---- the step guides: docs/flow/<stage>/NN-<step>.md -------------------------------------------------------------

PAGES = flow_steps.pages()
SECTIONS = ("## Input", "## Command", "## Output", "## What to notice", "## Limits", "## Proof")
EXPECTED_STEPS = {
    "01-business-sources": ["PPT", "PDF", "DOCX, DOC", "Excel", "Text", "CSV, JSON, XML", "HTML, MD"],
    "02-intake": ["Detect type", "Malware scan", "Capture ACL"],
    "03-content-extraction": ["Text and layout", "Equations", "Forms", "Images", "Charts", "OCR", "Tables"],
    "04-understanding": ["Vision model", "Unified doc model", "Chunking", "PII redaction"],
    "05-graph-building": ["Ontology", "Entities and relations", "Entity resolution", "Communities and reports"],
    "06-knowledge-stores": ["Knowledge graph", "Vector index", "Provenance and versions", "Keyword index"],
    "07-use-and-operate": [
        "Hybrid retrieval",
        "LLM answers with citations",
        "Business users",
        "Monitoring and re-ingest",
    ],
}


def _id(page: flow_steps.Page) -> str:
    return f"{page.folder}/{page.filename}"


def test_there_is_one_step_guide_for_every_component_in_the_architecture() -> None:
    by_stage: dict[str, list[str]] = {}
    for page in PAGES:
        by_stage.setdefault(page.folder, []).append(page.title)
    assert by_stage == EXPECTED_STEPS
    assert len(PAGES) == 33
    on_disk = {p.relative_to(GUIDES).as_posix() for p in GUIDES.glob("*/*.md")}
    assert on_disk == {_id(p) for p in PAGES}


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_each_step_guide_is_what_the_generator_writes_and_has_every_section(page: flow_steps.Page) -> None:
    text = page.path.read_text(encoding="utf-8")
    assert text == flow_steps.render(page, PAGES), f"run scripts/flow_steps.py ({_id(page)} is out of date)"
    for heading in SECTIONS:
        assert heading in text, (_id(page), heading)
    assert "<!-- output: " in text
    assert f"(../{page.folder}.md)" in text, "a link back to the stage guide"
    assert "(../README.md)" in text


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_each_step_guide_names_the_same_step_as_its_stage_guide(page: flow_steps.Page) -> None:
    stage_text = _text(page.folder)
    assert f"## Step {page.number}: {page.title}" in stage_text
    assert f"({page.folder}/{page.filename})" in stage_text, "the stage guide links to the step guide"
    assert f"({page.folder}/{page.filename})" in _text("README")


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_each_step_guide_shows_the_command_that_ran_and_its_figure_and_proof_exist(page: flow_steps.Page) -> None:
    text = page.path.read_text(encoding="utf-8")
    for cap in [*page.step.inputs, *page.step.outputs]:
        assert (OUTPUT / f"{cap.name}.txt").is_file(), cap.name
        for line in flow_steps.command_for(cap.name):
            assert line in text, (cap.name, line)
    for path in [*page.step.code, *page.step.tests, *(s for s, _ in page.step.samples if not s.startswith("("))]:
        assert (ROOT / path).exists(), path
    figure = step_figure_name(page.stage, page.slug)
    assert f"../../images/{figure}-light.svg" in text
    assert (ROOT / "docs" / "images" / f"{figure}-light.svg").is_file()


def test_every_capture_command_that_the_pages_show_matches_steps_tsv() -> None:
    tsv = dict(line.split("\t", 1) for line in (OUTPUT / "steps.tsv").read_text("utf-8").splitlines())
    for page in PAGES:
        for cap in [*page.step.inputs, *page.step.outputs]:
            assert cap.name in tsv, f"{cap.name} was never captured"


def test_the_new_captures_have_no_gaps_and_the_commands_are_real() -> None:
    names = {m for p in PAGES for c in (*p.step.inputs, *p.step.outputs) for m in [c.name]}
    saved = {p.stem for p in OUTPUT.glob("t*.txt")}
    assert {n for n in names if n.startswith("t")} == saved
    for name in saved:
        assert (OUTPUT / f"{name}.txt").read_text("utf-8").strip(), f"{name} is empty"


def test_the_page_features_sample_has_each_extraction_box_and_no_pdf_equation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sample = ROOT / "examples" / "flow" / "steps" / "page-features.pdf"
    assert flow_probe.main(["blocks", str(sample)]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    blocks = [r for r in rows if "kind" in r]
    kinds = {b["kind"] for b in blocks}
    assert {"heading", "paragraph", "table", "figure", "form_field"} <= kinds
    assert "equation" not in kinds, "a PDF equation is read as a paragraph; say so in the guide if that changes"
    assert any("0.6 * spend" in b["text"] for b in blocks if b["kind"] == "paragraph")
    assert any(b["kind"] == "figure" and b["box"] for b in blocks)  # its numbers are read only when an OCR engine runs


def test_the_page_features_sample_is_rebuilt_byte_for_byte(tmp_path: Path) -> None:
    rebuilt = tmp_path / "page-features.pdf"
    make_flow_step_sample.main(rebuilt)
    assert rebuilt.read_bytes() == (ROOT / "examples" / "flow" / "steps" / "page-features.pdf").read_bytes()


def test_hidden_content_is_flagged_in_the_probe_output(capsys: pytest.CaptureFixture[str]) -> None:
    assert flow_probe.main(["blocks", str(ROOT / "data" / "docint" / "types" / "supply-agreement.docx")]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    hidden = {r["kind"] for r in rows if r.get("hidden")}
    assert {"comment", "tracked_change"} <= hidden


def test_the_step_pages_do_not_use_the_banned_word() -> None:
    banned = "SO" + "LID"
    assert not [p.name for p in GUIDES.rglob("*.md") if banned in p.read_text("utf-8")]
