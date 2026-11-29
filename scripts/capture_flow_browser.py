"""Neo4j Browser screenshots for the flow guides, taken from the live database after `./run.sh docs graph build`.

Each shot runs a real Cypher query in the real Neo4j Browser (Playwright drives the installed Google Chrome) and saves
what the page shows to docs/images/flow/. It reuses the browser steps of the walkthrough capture.

    uv run --with playwright --with pillow python scripts/capture_flow_browser.py [--only name,name]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import capture_walkthrough_browser as wb
from localenv import env

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images" / "flow"

STYLES = {
    "Document": {"color": "#4C8DFF", "size": 60, "captions": ["id"]},
    "Section": {"color": "#94A3B8", "size": 40, "captions": ["title"]},
    "Chunk": {"color": "#FFD166", "size": 40, "captions": ["id"]},
    "Table": {"color": "#34C38F", "size": 46, "captions": ["id"]},
    "Figure": {"color": "#E879A6", "size": 46, "captions": ["id"]},
    "Mention": {"color": "#CBD5E1", "size": 30, "captions": ["text"]},
    "Entity": {"color": "#A78BFA", "size": 48, "captions": ["name"]},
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
    "PARTY_TO",
    "HAS_CLAUSE",
    "HAS_OBLIGATION",
    "SUPPLIES",
    "IN_COMMUNITY",
    "NEXT",
)
RELATIONS = "PARTY_TO|HAS_CLAUSE|HAS_OBLIGATION|SUPPLIES|GOVERNED_BY|RELATED_TO|SAME_AS"

SHOTS = (
    wb.Shot(
        "flow-lexical-graph",
        "flow",
        "MATCH p = (d:Document {id: 'VENDOR-RISK-REVIEW@1'})-[:HAS_SECTION|HAS_CHUNK|HAS_TABLE|HAS_FIGURE*1..2]->()\n"
        "RETURN p",
    ),
    wb.Shot(
        "flow-entity-graph",
        "flow",
        f"MATCH p = (a:Entity)-[:{RELATIONS}]->(b:Entity)\nRETURN p",
    ),
    wb.Shot(
        "flow-resolution",
        "flow",
        "MATCH p = (d:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(:Chunk)-[:HAS_MENTION]->(:Mention)"
        "-[:RESOLVES_TO]->(e:Entity)\nWHERE e.name IN ['ABC Ltd', 'ABC Limited']\n"
        "OPTIONAL MATCH q = (e)-[:SAME_AS]-(:Entity)\nRETURN p, q",
    ),
    wb.Shot(
        "flow-communities",
        "flow",
        "MATCH p = (e:Entity)-[:IN_COMMUNITY]->(c:Community)\nRETURN p",
    ),
    wb.Shot(
        "flow-knowledge-graph",
        "flow",
        "MATCH p = ()-[r:HAS_SECTION|HAS_CHUNK|HAS_MENTION|RESOLVES_TO|SAME_AS|PARTY_TO|HAS_CLAUSE|IN_COMMUNITY]->()\n"
        "RETURN p",
    ),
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
