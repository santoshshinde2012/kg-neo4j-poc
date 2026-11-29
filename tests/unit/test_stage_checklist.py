"""The stage checklist and the stage-map figure list the same boxes, and every proof it names exists."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = (ROOT / "docs" / "article-coverage.md").read_text(encoding="utf-8")
FIGURE = (ROOT / "scripts" / "visuals" / "stage_map.py").read_text(encoding="utf-8")
ROW = re.compile(
    r"^\| ([1-7] [A-Za-z ]+) \| ([^|]+) \| (covered|partial) \| (.+?) \| `(.+?)` \| `(.+?)` \| (.+) \|$", re.M
)
CARD = re.compile(r'\("([^"]+)", "[a-z0-9-]+", "[a-z]+"\)')


def test_the_checklist_lists_the_figure_boxes_in_the_same_order() -> None:
    rows = [m[2].strip() for m in ROW.finditer(DOC)]
    assert rows == CARD.findall(FIGURE)


def test_the_seven_stages_are_all_present_in_order() -> None:
    stages = list(dict.fromkeys(m[1] for m in ROW.finditer(DOC)))
    assert stages == [
        "1 Business sources",
        "2 Intake",
        "3 Content extraction",
        "4 Understanding",
        "5 Graph building",
        "6 Knowledge stores",
        "7 Use and operate",
    ]


def test_every_code_and_test_path_exists_and_every_command_is_a_run_sh_command() -> None:
    for m in ROW.finditer(DOC):
        for path in [*re.findall(r"`([^`]+)`", m[4]), m[6]]:
            assert (ROOT / path).exists(), path
        assert m[5].startswith("./run.sh "), m[5]
