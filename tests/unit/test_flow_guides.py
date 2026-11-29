"""The flow guides in docs/flow/ match the stage checklist, show real saved output, and name proof that exists."""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import flow_probe  # noqa: E402
import sync_flow  # noqa: E402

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
    for guide in sorted(GUIDES.glob("*.md")):
        text = guide.read_text(encoding="utf-8")
        assert sync_flow.render(text) == text, f"{guide.name}: run scripts/sync_flow.py"


def test_every_saved_output_is_used_and_every_output_marker_has_a_file() -> None:
    used = {m for g in GUIDES.glob("*.md") for m in re.findall(r"<!-- output: ([\w-]+) -->", g.read_text("utf-8"))}
    saved = {p.stem for p in OUTPUT.glob("*.txt")} - {"steps"}
    assert used <= saved, sorted(used - saved)
    unused = {s for s in saved if not s.startswith("00-")} - used
    assert not unused, sorted(unused)


def test_every_snapshot_the_guides_name_exists_and_every_snapshot_is_used() -> None:
    text = "".join(g.read_text("utf-8") for g in GUIDES.glob("*.md"))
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
    for guide in GUIDES.glob("*.md"):
        for line in re.findall(r"^uv run python scripts/flow_probe\.py (.+)$", guide.read_text("utf-8"), flags=re.M):
            parser.parse_args(shlex.split(line))
            seen += 1
    assert seen >= 15


def test_the_sample_inputs_exist_and_the_manifest_names_them() -> None:
    folder = ROOT / "examples" / "flow" / "input"
    manifest = (folder / "manifest.json").read_text("utf-8")
    for name in ("vendor-risk-review.pdf", "acme-supply-agreement-v2.md"):
        assert (folder / name).is_file()
        assert name in manifest
