"""The documents walkthrough has a diagram, input, command and real output for every step, and ends honestly."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_flow  # noqa: E402

PAGE = ROOT / "docs" / "document-walkthrough.md"
TEXT = PAGE.read_text(encoding="utf-8")
STEPS = re.split(r"^## Step \d+: .+$", TEXT, flags=re.M)[1:]
RUNGS = ("ANSWER", "ANSWER WITH A WARNING", "PARTIAL ANSWER", "COULD NOT ANSWER")


def test_it_has_nine_numbered_steps() -> None:
    numbers = [int(n) for n in re.findall(r"^## Step (\d+):", TEXT, flags=re.M)]
    assert numbers == list(range(1, 10))


def test_each_step_has_a_diagram_input_command_and_output() -> None:
    for number, body in enumerate(STEPS, start=1):
        step = body.split("\n## ")[0]
        assert "<picture>" in step, number
        for label in ("**Input**", "**Run**", "**Output**"):
            assert label in step, (number, label)
        assert "```bash" in step, number
        assert "<!-- output: " in step or "(Neo4j Browser snapshot)" in step, number


def test_each_step_diagram_exists_in_both_themes() -> None:
    for name in re.findall(r"images/(walk-[\w-]+)-light\.svg", TEXT):
        for theme in ("light", "dark"):
            for ext in ("svg", "png"):
                assert (ROOT / "docs" / "images" / f"{name}-{theme}.{ext}").is_file(), (name, theme, ext)


def test_the_four_rungs_are_each_shown_with_real_output() -> None:
    shown = dict.fromkeys(RUNGS, False)
    for name in re.findall(r"<!-- output: (s7-ask-[\w-]+) -->", TEXT):
        first = (ROOT / "examples" / "flow" / "output" / f"{name}.txt").read_text(encoding="utf-8").splitlines()[0]
        shown[first[1 : first.index("]")]] = True
    assert all(shown.values()), shown


def test_it_closes_with_advantages_limits_and_next_steps() -> None:
    for heading in ("## Advantages", "## Limits", "## Next steps"):
        assert heading in TEXT


def test_the_outputs_are_what_the_last_run_saved() -> None:
    assert sync_flow.render(TEXT) == TEXT, "run scripts/sync_flow.py"
    assert PAGE in [sync_flow.WALKTHROUGH]
