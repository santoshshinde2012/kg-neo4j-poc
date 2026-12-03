"""docs/README.md links every page under docs/, and every relative link in every Markdown file resolves."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
MARKDOWN = [
    ROOT / "README.md",
    ROOT / "CHANGELOG.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "SECURITY.md",
    *sorted(DOCS.rglob("*.md")),
]
LINK = re.compile(r"\]\(([^)\s]+)\)")


def _slug(heading: str) -> str:
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower().replace("`", ""))
    return text.replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    found = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"#{1,6}\s+(.*)", line)
        if match:
            found.add(_slug(match.group(1)))
    return found


def test_the_docs_index_links_every_page_in_docs() -> None:
    index = (DOCS / "README.md").read_text(encoding="utf-8")
    linked = {m.group(1).split("#")[0] for m in LINK.finditer(index)}
    pages = {p.relative_to(DOCS).as_posix() for p in DOCS.glob("*.md") if p.name != "README.md"}
    assert not pages - linked, f"add to docs/README.md: {sorted(pages - linked)}"
    assert "flow/README.md" in linked


def _linked_pages(page: Path) -> set[Path]:
    text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.DOTALL)
    found = set()
    for match in LINK.finditer(text):
        file_part = match.group(1).partition("#")[0]
        if file_part.endswith(".md") and not file_part.startswith(("http://", "https://")):
            found.add((page.parent / file_part).resolve())
    return found


def test_every_page_under_docs_is_reachable_from_the_docs_index() -> None:
    # pages in subfolders (flow/, research/) count too: each must be one or more links away from docs/README.md
    seen = {(DOCS / "README.md").resolve()}
    todo = list(seen)
    while todo:
        for target in _linked_pages(todo.pop()):
            if target not in seen and target.is_relative_to(DOCS.resolve()) and target.exists():
                seen.add(target)
                todo.append(target)
    pages = {p.resolve() for p in DOCS.rglob("*.md")}
    unreachable = sorted(p.relative_to(DOCS.resolve()).as_posix() for p in pages - seen)
    assert not unreachable, f"link these from docs/README.md or a page it links: {unreachable}"


def test_the_readme_links_the_docs_index() -> None:
    assert "docs/README.md" in (ROOT / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", MARKDOWN, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_relative_link_and_anchor_resolves(doc: Path) -> None:
    text = re.sub(r"```.*?```", "", doc.read_text(encoding="utf-8"), flags=re.DOTALL)
    broken = []
    for match in LINK.finditer(text):
        target = match.group(1)
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        file_part, _, anchor = target.partition("#")
        path = doc if not file_part else (doc.parent / file_part).resolve()
        if not path.exists() or (anchor and path.suffix == ".md" and anchor not in _anchors(path)):
            broken.append(target)
    assert not broken, broken
