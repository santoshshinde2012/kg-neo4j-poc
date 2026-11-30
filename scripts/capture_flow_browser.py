"""Neo4j Browser screenshots for the flow guides, taken from the live database after `./run.sh docs graph build`.

Each shot runs a real Cypher query in the real Neo4j Browser (Playwright drives the installed Google Chrome) and saves
what the page shows to docs/images/flow/. It reuses the browser steps of the walkthrough capture.

    uv run --with playwright --with pillow python scripts/capture_flow_browser.py [--only name,name]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import browser_style
import capture_walkthrough_browser as wb
from localenv import env

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images" / "flow"

STYLES = browser_style.DOCUMENT_STYLES
RELS = browser_style.DOCUMENT_RELATIONS
QUERIES = ROOT / "examples" / "flow" / "queries"


def _query(name: str) -> str:
    return (QUERIES / f"{name}.cypher").read_text(encoding="utf-8").strip().rstrip(";")


# One shot per view that a step guide shows. Each is drawn for the light and the dark theme; the layout is hierarchical
# where the graph is a tree and force based where it is a network.
# Clause names such as "Acme Supply Agreement: Notice period" are long; a bigger circle shows more of them.
LONG_NAMES = {"Entity": {"size": 96}, "Community": {"size": 110}}

SHOTS = (
    wb.Shot("flow-lexical-graph", "flow", _query("view-lexical"), themed=True, layout="hierarchical"),
    wb.Shot("flow-chunks", "flow", _query("view-chunks"), themed=True, layout="hierarchical"),
    wb.Shot(
        "flow-schema",
        "flow",
        _query("view-schema"),
        style=browser_style.SCHEMA_STYLES,
        themed=True,
        layout="hierarchical",
        size=(1000, 1700),
    ),
    wb.Shot(
        "flow-entity-graph", "flow", _query("view-entity-graph"), style=LONG_NAMES, themed=True, layout="hierarchical"
    ),
    wb.Shot("flow-resolution", "flow", _query("view-resolution"), themed=True),
    wb.Shot(
        "flow-communities", "flow", _query("view-communities"), style=LONG_NAMES, themed=True, layout="hierarchical"
    ),
    wb.Shot(
        "flow-knowledge-graph",
        "flow",
        _query("view-knowledge-graph"),
        style=browser_style.WHOLE_GRAPH_SIZES,
        themed=True,
        size=(1600, 1100),
    ),
    wb.Shot("flow-vector", "flow", _query("view-vector"), themed=True, layout="hierarchical"),
    wb.Shot("flow-provenance", "flow", _query("view-provenance"), themed=True, layout="hierarchical"),
    wb.Shot("flow-keyword", "flow", _query("view-keyword"), themed=True, layout="hierarchical"),
    wb.Shot("flow-hybrid", "flow", _query("view-hybrid"), themed=True, layout="hierarchical"),
    wb.Shot("flow-citation", "flow", _query("view-citation"), themed=True),
    wb.Shot("flow-monitoring", "flow", _query("view-monitoring"), themed=True),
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
            if names is None or shot.name in names:
                wb._shoot(browser, shot, target, debug=False)
        browser.close()


if __name__ == "__main__":
    main()
