"""The sign-in walkthrough shows real output for every step, and the outputs prove what the page claims."""

from __future__ import annotations

import re
from pathlib import Path

import sync_sign_in

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs" / "sign-in-walkthrough.md"
TEXT = PAGE.read_text(encoding="utf-8")
OUT = ROOT / "examples" / "sign-in" / "output"


def saved(name: str) -> str:
    return (OUT / f"{name}.txt").read_text(encoding="utf-8")


def test_it_has_ten_numbered_steps_each_with_a_diagram_command_and_output() -> None:
    assert [int(n) for n in re.findall(r"^## Step (\d+):", TEXT, flags=re.M)] == list(range(1, 11))
    for body in re.split(r"^## Step \d+: .+$", TEXT, flags=re.M)[1:]:
        step = body.split("\n## ")[0]
        for label in ("<picture>", "**Input**", "**Run**", "**Output**", "```bash", "<!-- output: ", "**Limits.**"):
            assert label in step, label


def test_every_figure_exists_in_both_themes() -> None:
    names = re.findall(r"images/sign-in/(sign-in-[\w-]+)-light\.svg", TEXT)
    assert len(names) == 10
    for name in names:
        for theme in ("light", "dark"):
            for ext in ("svg", "png"):
                assert (ROOT / "docs" / "images" / "sign-in" / f"{name}-{theme}.{ext}").is_file()


def test_the_outputs_are_what_the_last_run_saved_and_every_step_succeeded_or_was_meant_to_fail() -> None:
    assert sync_sign_in.render(TEXT) == TEXT, "run scripts/sync_sign_in.py"
    codes = dict(line.split("\t") for line in (OUT / "exit-codes.tsv").read_text("utf-8").splitlines())
    assert {k for k, v in codes.items() if v != "0"} == {"s04-after-logout"}  # asking after sign-out is refused
    used = set(re.findall(r"<!-- output: ([\w-]+) -->", TEXT))
    assert used == set(codes)


def test_the_saved_run_shows_different_answers_removal_and_a_rights_change() -> None:
    for name, doc, seen in (
        ("s06-risk", "VENDOR-RISKS@1", {"santosh": True, "leo": False, "ravi": True, "dana": False}),
        ("s06-master", "VENDOR-MASTER@1", {"santosh": True, "dana": False}),  # /finance/ap is not /finance
    ):
        for user, sees in seen.items():
            sources = saved(name).split(f"\n{user} ")[1].split("\n")[1]
            assert (doc in sources) is sees, (name, user)
    assert "VENDOR-RISKS@1" not in saved("s07-ask")
    assert "VENDOR-RISKS@1" in saved("s07-ask-again")
    assert "VENDOR-RISKS@1" in saved("s08-ask")
    assert "VENDOR-RISKS@1" not in saved("s08-ask-again")
    assert "HTTP 401" in saved("s05-no-token")
    assert "HTTP 401" in saved("s05-bad-token")
    assert '"basis": "token"' in saved("s05-whoami")
    assert "as stated (not verified" in saved("s04-stated")


def test_no_secret_reaches_the_saved_outputs() -> None:
    every = "\n".join(p.read_text(encoding="utf-8") for p in OUT.glob("*.txt"))
    assert "demo-Pass" not in every
    assert not re.search(r"eyJ[\w-]{20,}\.[\w-]{20,}\.", every), "a token was saved"
