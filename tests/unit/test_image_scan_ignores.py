"""Every accepted image finding says where it is and why, and expires, so the decision is made again."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IGNORE = ROOT / "deploy" / "scan" / "trivyignore.yaml"
ENTRY = re.compile(r'^  - id: (\S+)\n    statement: "([^"]+)"\n    expired_at: (\d{4}-\d{2}-\d{2})$', re.M)


def test_every_ignored_finding_has_a_reason_and_an_expiry_at_most_ninety_days_away() -> None:
    text = IGNORE.read_text(encoding="utf-8")
    entries = ENTRY.findall(text)
    assert text.count("  - id: ") == len(entries), "every entry needs id, statement and expired_at, in that order"
    ids = [vid for vid, _, _ in entries]
    assert len(ids) == len(set(ids)), "one entry per finding"
    for vid, statement, expires in entries:
        assert re.fullmatch(r"(CVE-\d{4}-\d+|GHSA(-[a-z0-9]{4}){3})", vid), vid
        assert "fixed in" in statement, f"{vid}: say which version fixes it"
        assert dt.date.fromisoformat(expires) <= dt.datetime.now(dt.UTC).date() + dt.timedelta(days=90), vid
