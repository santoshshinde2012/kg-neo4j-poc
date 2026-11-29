"""The article coverage checklist stays honest: every point has a status, counts add up, proofs exist."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "article-coverage.md"
STATUSES = ("covered", "partial", "doc-only", "external", "planned")
ROW = re.compile(r"^\| (A[12]-[A-Z]?\d+) \| (.+?) \| (\w[\w-]*) \| (.+) \|$", re.MULTILINE)


def _rows() -> list[tuple[str, str, str, str]]:
    return [(m[1], m[2], m[3], m[4]) for m in ROW.finditer(DOC.read_text(encoding="utf-8"))]


def test_every_row_has_a_known_status_and_a_unique_id() -> None:
    rows = _rows()
    assert len(rows) >= 150
    ids = [r[0] for r in rows]
    assert len(ids) == len(set(ids))
    assert {r[2] for r in rows} <= set(STATUSES)


def test_the_summary_line_matches_the_table() -> None:
    rows = _rows()
    counts = {s: sum(1 for r in rows if r[2] == s) for s in STATUSES}
    expected = f"**{len(rows)} points:** " + ", ".join(f"{counts[s]} {s}" for s in STATUSES) + "."
    assert expected in DOC.read_text(encoding="utf-8")


def test_the_seventeen_open_decisions_and_all_faq_challenges_are_listed() -> None:
    ids = {r[0] for r in _rows()}
    assert {f"A2-D{n:02d}" for n in range(1, 18)} <= ids
    assert {f"A1-F{n:02d}" for n in range(1, 18)} <= ids


def test_covered_and_partial_rows_name_proof_that_exists() -> None:
    missing: list[str] = []
    for ident, _item, status, proof in _rows():
        if status not in {"covered", "partial"}:
            continue
        spans = re.findall(r"`([^`]+)`", proof)
        paths = [s for s in spans if "/" in s and not s.startswith("./")]
        if not spans:
            missing.append(f"{ident}: no proof named")
        missing.extend(f"{ident}: {p}" for p in paths if not (ROOT / p).exists())
    assert not missing, missing


def test_access_control_points_point_to_the_separate_article_and_nothing_else_is_external() -> None:
    for ident, _item, status, proof in _rows():
        if status == "external":
            assert "separate access-control article and POC" in proof, ident
    assert not (ROOT / "src" / "kg_poc" / "docint" / "access.py").exists()


def test_planned_rows_name_the_part_that_builds_them() -> None:
    bad = [r[0] for r in _rows() if r[2] == "planned" and not re.search(r"part [1-9]", r[3])]
    assert not bad, bad
