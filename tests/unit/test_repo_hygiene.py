"""Repository hygiene: the community files exist, no secret or key is committed, and local hooks are pinned."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
COMMUNITY_FILES = [
    "LICENSE",
    "README.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "CITATION.cff",
    "CHANGELOG.md",
    ".editorconfig",
    ".gitattributes",
    ".pre-commit-config.yaml",
    ".github/pull_request_template.md",
    ".github/ISSUE_TEMPLATE/bug_report.md",
]
# What a leaked credential looks like: a PEM private key with its body, a signed JWT, a cloud or forge token.
SECRETS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*\n[A-Za-z0-9+/=]{40,}"),
    "signed JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{20,}"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
}
NEVER_TRACKED = re.compile(r"(^|/)(\.env|.*\.pem|.*\.key|id_rsa|id_ed25519|.*\.p12)$")


def _tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)  # noqa: S607
    return [line for line in out.stdout.splitlines() if line]


@pytest.fixture(scope="module")
def tracked() -> list[str]:
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    return _tracked()


@pytest.mark.parametrize("name", COMMUNITY_FILES)
def test_every_community_file_is_present(name: str) -> None:
    assert (ROOT / name).is_file(), name


def test_no_secret_or_key_file_is_committed(tracked: list[str]) -> None:
    assert not [p for p in tracked if NEVER_TRACKED.search(p) and not p.endswith(".env.example")]
    found = []
    for name in tracked:
        path = ROOT / name
        if not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        data = path.read_bytes()
        if b"\0" in data[:4096]:
            continue
        text = data.decode("utf-8", errors="ignore")
        found += [f"{name}: {kind}" for kind, pattern in SECRETS.items() if pattern.search(text)]
    assert not found, found


def test_the_env_file_is_ignored_and_the_example_holds_no_secret_value() -> None:
    assert ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if re.search(r"(SECRET|TOKEN)$", key.strip()):
            assert not value.split("#")[0].strip(), f"{key} must be empty in .env.example"


def test_text_files_use_lf_line_endings(tracked: list[str]) -> None:
    crlf = []
    for name in tracked:
        path = ROOT / name
        if path.is_file() and path.stat().st_size < 2_000_000:
            data = path.read_bytes()
            if b"\0" not in data[:4096] and b"\r\n" in data and not name.endswith((".pdf", ".png")):
                crlf.append(name)
    assert not crlf, crlf


def test_remote_hooks_are_pinned_to_a_commit() -> None:
    config = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    revs = re.findall(r"^\s+rev:\s*(\S+)", config, flags=re.MULTILINE)
    assert revs
    assert all(re.fullmatch(r"[0-9a-f]{40}", rev) for rev in revs), revs
