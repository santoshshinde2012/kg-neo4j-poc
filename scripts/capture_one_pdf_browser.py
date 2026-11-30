"""Neo4j Browser screenshots for docs/one-pdf-journey.md, taken from the live database after the one-PDF run.

Each shot runs a real Cypher query (the same text as in examples/one-pdf/queries/) in the real Neo4j Browser (Playwright
drives the installed Google Chrome) and saves what the page shows to docs/images/one-pdf/.

    uv run --with playwright --with pillow python scripts/capture_one_pdf_browser.py [--only name,name]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import capture_walkthrough_browser as wb
from localenv import env

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images" / "one-pdf"
QUERIES = ROOT / "examples" / "one-pdf" / "queries"

STYLES = {
    "Document": {"color": "#4C8DFF", "size": 60, "captions": ["id"]},
    "Section": {"color": "#94A3B8", "size": 42, "captions": ["title"]},
    "Chunk": {"color": "#FFD166", "size": 40, "captions": ["id"]},
    "Table": {"color": "#34C38F", "size": 46, "captions": ["id"]},
    "Figure": {"color": "#E879A6", "size": 46, "captions": ["id"]},
    "Mention": {"color": "#CBD5E1", "size": 28, "captions": ["name"]},
    "Entity": {"color": "#A78BFA", "size": 50, "captions": ["name"]},
    "Community": {"color": "#EF4444", "size": 62, "captions": ["title"]},
}
RELS = (
    "HAS_SECTION",
    "HAS_CHUNK",
    "HAS_TABLE",
    "HAS_FIGURE",
    "HAS_MENTION",
    "RESOLVES_TO",
    "SAME_AS",
    "SUPPLIES",
    "PARTY_TO",
    "GOVERNED_BY",
    "RELATED_TO",
    "IN_COMMUNITY",
    "NEXT",
)


def _query(name: str) -> str:
    return (QUERIES / f"{name}.cypher").read_text(encoding="utf-8").strip().rstrip(";")


_SCHEMA_CAPTIONS = {label: {"captions": ["name"], "size": 54} for label in STYLES}

SHOTS = (
    wb.Shot("one-pdf-lexical", "one-pdf", _query("view-lexical")),
    wb.Shot("one-pdf-entities-in-chunks", "one-pdf", _query("view-entities-in-chunks")),
    wb.Shot("one-pdf-entity-network", "one-pdf", _query("view-entity-network")),
    wb.Shot("one-pdf-schema", "one-pdf", _query("view-schema"), style=_SCHEMA_CAPTIONS),
    wb.Shot("one-pdf-communities", "one-pdf", _query("view-communities")),
    wb.Shot("one-pdf-keyword", "one-pdf", _query("view-keyword")),
    wb.Shot("one-pdf-vector", "one-pdf", _query("view-vector")),
    wb.Shot("one-pdf-expansion", "one-pdf", _query("view-expansion")),
    wb.Shot("one-pdf-citation-path", "one-pdf", _query("view-citation-path")),
    wb.Shot("one-pdf-keyword-table", "one-pdf", _query("keyword"), view="table"),
    wb.Shot("one-pdf-vector-table", "one-pdf", _query("retrieval-vector"), view="table"),
    wb.Shot("one-pdf-expansion-table", "one-pdf", _query("retrieval-expansion"), view="table"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma separated shot names")
    parser.add_argument("--http-url", default=f"http://127.0.0.1:{env('NEO4J_HTTP_PORT', '17474')}/browser/")
    parser.add_argument("--host", default=f"127.0.0.1:{env('NEO4J_BOLT_PORT', '17687')}")
    parser.add_argument("--user", default=env("NEO4J_USER", "neo4j"))
    parser.add_argument("--password", default=env("NEO4J_PASSWORD", "kgpoc-local-only"))
    args = parser.parse_args()
    names = set(args.only.split(",")) if args.only else None

    from playwright.sync_api import sync_playwright  # noqa: PLC0415

    wb.NODE_STYLES.clear()
    wb.NODE_STYLES.update(STYLES)
    wb.REL_TYPES = RELS  # type: ignore[assignment]
    wb.OUT = OUT
    OUT.mkdir(parents=True, exist_ok=True)
    target = wb.Target(args.http_url, args.host, args.user, args.password)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--hide-scrollbars",
                "--use-gl=swiftshader",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--ignore-gpu-blocklist",
                "--enable-webgl",
                "--disable-gpu-sandbox",
            ],
        )
        for shot in SHOTS:
            if names is None or shot.name in names:
                wb._shoot(browser, shot, target, debug=False)
        browser.close()


if __name__ == "__main__":
    main()
