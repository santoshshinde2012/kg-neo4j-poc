"""Neo4j Browser screenshots for docs/one-pdf-journey.md, taken from the live database after the one-PDF run.

Each shot runs a real Cypher query (the same text as in examples/one-pdf/queries/) in the real Neo4j Browser (Playwright
drives the installed Google Chrome) and saves what the page shows to docs/images/one-pdf/.

    uv run --with playwright --with pillow python scripts/capture_one_pdf_browser.py [--only name,name]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import browser_style
import capture_walkthrough_browser as wb
from localenv import env

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images" / "one-pdf"
QUERIES = ROOT / "examples" / "one-pdf" / "queries"

STYLES = browser_style.DOCUMENT_STYLES
RELS = browser_style.DOCUMENT_RELATIONS


def _query(name: str) -> str:
    return (QUERIES / f"{name}.cypher").read_text(encoding="utf-8").strip().rstrip(";")


# Every graph view is drawn for the Browser's light and dark themes. The layout is hierarchical where the graph is a
# tree (the document map, the citation path, the versions) and force based where it is a network.
SHOTS = (
    wb.Shot(
        "one-pdf-whole-graph",
        "one-pdf",
        _query("view-whole-graph"),
        style=browser_style.WHOLE_GRAPH_SIZES,
        themed=True,
        size=(1600, 1100),
    ),
    wb.Shot(
        "one-pdf-schema",
        "one-pdf",
        _query("view-schema"),
        style=browser_style.SCHEMA_STYLES,
        themed=True,
        layout="hierarchical",
    ),
    wb.Shot("one-pdf-lexical", "one-pdf", _query("view-lexical"), themed=True, layout="hierarchical"),
    wb.Shot("one-pdf-embedded", "one-pdf", _query("view-embedded"), themed=True, layout="hierarchical"),
    wb.Shot("one-pdf-entities-in-chunks", "one-pdf", _query("view-entities-in-chunks"), themed=True),
    wb.Shot("one-pdf-entity-network", "one-pdf", _query("view-entity-network"), themed=True),
    wb.Shot("one-pdf-same-as", "one-pdf", _query("view-same-as"), themed=True),
    wb.Shot("one-pdf-communities", "one-pdf", _query("view-communities"), themed=True),
    wb.Shot("one-pdf-keyword", "one-pdf", _query("view-keyword"), themed=True, layout="hierarchical"),
    wb.Shot("one-pdf-vector", "one-pdf", _query("view-vector"), themed=True, layout="hierarchical"),
    wb.Shot("one-pdf-expansion", "one-pdf", _query("view-expansion"), themed=True),
    wb.Shot("one-pdf-citation-path", "one-pdf", _query("view-citation-path"), themed=True),
    wb.Shot("one-pdf-versions-two", "one-pdf", _query("view-versions"), themed=True, layout="hierarchical"),
    wb.Shot("one-pdf-versions-one", "one-pdf", _query("view-versions"), themed=True, layout="hierarchical"),
    wb.Shot("one-pdf-keyword-table", "one-pdf", _query("keyword"), view="table", themed=True),
    wb.Shot("one-pdf-vector-table", "one-pdf", _query("retrieval-vector"), view="table", themed=True),
    wb.Shot("one-pdf-expansion-table", "one-pdf", _query("retrieval-expansion"), view="table", themed=True),
)
# The two lifecycle views are taken at their own moment (after the update, after the delete), not with the rest.
LIFECYCLE = {"one-pdf-versions-two", "one-pdf-versions-one"}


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
    wb.REL_TYPES = RELS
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
            if (names is None and shot.name not in LIFECYCLE) or (names is not None and shot.name in names):
                wb._shoot(browser, shot, target, debug=False)
        browser.close()


if __name__ == "__main__":
    main()
