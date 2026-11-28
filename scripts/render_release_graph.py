"""Draw the R0001 Chicken wings / Convection subgraph from a live Neo4j query.

The figure has no title in the image. Labels sit next to nodes. Arrows have no
text on them. Relationship names sit beside the strokes, not on them.

    uv run python scripts/render_release_graph.py
    uv run python scripts/render_release_graph.py --from-json results/r0001-convection-graph.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from neo4j import GraphDatabase

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from render_diagrams import Fig, bottom, left, right, top  # type: ignore[import-not-found]  # noqa: E402

ROOT = SCRIPT_DIR.parent
OUT = ROOT / "docs" / "images"
RESULTS = ROOT / "results"
DEFAULT_JSON = RESULTS / "r0001-convection-graph.json"

DATA_QUERY = """
MATCH (food:Food {name: 'Chicken wings', release_id: $release_id})
MATCH (mode:Mode {name: 'Convection', release_id: $release_id})
MATCH (u:UseInstruction {release_id: $release_id})-[:FOR_FOOD]->(food)
MATCH (u)-[:IN_MODE]->(mode)
MATCH (u)-[:FOR_APPLIANCE]->(a:Appliance)
MATCH (u)-[:STATED_IN]->(m:Manual)
OPTIONAL MATCH (a)-[:HAS_FEATURE]->(f:Feature)
OPTIONAL MATCH (a)-[:HAS_MANUAL]->(m)
RETURN u, a, m, f, food, mode
"""

ICON = {
    "Appliance": "box",
    "Food": "food",
    "Mode": "mode",
    "Manual": "file",
    "Feature": "spark",
    "UseInstruction": "table",
}

KEEP_PROPS = {
    "id",
    "name",
    "assertion_id",
    "version_id",
    "accessory",
    "temperature_text",
    "unit",
    "cook_time",
    "region",
    "appliance_id",
}

# Shared rails. The two Compact Oven uses are stacked, so their downward and
# upward edges detour through the open column to their left instead of crossing
# a box.
FOOD_RAIL_Y = 180.0
MODE_RAIL_Y = 580.0
CO_FOOD_X = 950.0
CO_MODE_X = 880.0
CO_STATED_X = 920.0
HO_STATED_DX = -40.0


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _node_id(label: str, props: dict[str, Any]) -> str:
    if label == "UseInstruction":
        return str(props["assertion_id"])
    if label == "Manual":
        return str(props["version_id"])
    return str(props["id"])


def _node_name(label: str, props: dict[str, Any]) -> str:
    if label == "UseInstruction":
        temp = str(props.get("temperature_text", "")).strip()
        unit = str(props.get("unit", "")).strip()
        accessory = str(props.get("accessory", "")).strip()
        return f"{temp} {unit}, {accessory}".replace("  ", " ").strip(", ")
    if label == "Manual":
        return str(props["version_id"])
    return str(props["name"])


def fetch_subgraph(uri: str, user: str, password: str, release_id: str) -> dict[str, Any]:
    driver = GraphDatabase.driver(uri, auth=(user, password))
    nodes: dict[str, dict[str, Any]] = {}
    edges: set[tuple[str, str, str]] = set()
    try:
        with driver.session() as session:
            for rec in session.run(DATA_QUERY, release_id=release_id):
                packed: list[tuple[str, dict[str, Any]]] = [
                    ("UseInstruction", dict(rec["u"])),
                    ("Appliance", dict(rec["a"])),
                    ("Manual", dict(rec["m"])),
                    ("Food", dict(rec["food"])),
                    ("Mode", dict(rec["mode"])),
                ]
                if rec["f"] is not None:
                    packed.append(("Feature", dict(rec["f"])))
                ids: dict[str, str] = {}
                for label, props in packed:
                    nid = _node_id(label, props)
                    ids[label] = nid
                    nodes[nid] = {
                        "id": nid,
                        "label": label,
                        "name": _node_name(label, props),
                        "props": {k: v for k, v in props.items() if k in KEEP_PROPS},
                    }
                use_id = ids["UseInstruction"]
                edges.add((use_id, "FOR_APPLIANCE", ids["Appliance"]))
                edges.add((use_id, "STATED_IN", ids["Manual"]))
                edges.add((use_id, "FOR_FOOD", ids["Food"]))
                edges.add((use_id, "IN_MODE", ids["Mode"]))
                edges.add((ids["Appliance"], "HAS_MANUAL", ids["Manual"]))
                if "Feature" in ids:
                    edges.add((ids["Appliance"], "HAS_FEATURE", ids["Feature"]))
    finally:
        driver.close()
    captured = datetime.now(ZoneInfo("Asia/Calcutta")).strftime("%Y-%m-%d %H:%M %Z")
    return {
        "release_id": release_id,
        "captured_on": captured,
        "nodes": sorted(nodes.values(), key=lambda n: (str(n["label"]), str(n["id"]))),
        "edges": [{"start": s, "type": t, "end": e} for s, t, e in sorted(edges)],
    }


def _cx(box: tuple[float, float, float, float]) -> float:
    return box[0] + box[2] / 2


def _cy(box: tuple[float, float, float, float]) -> float:
    return box[1] + box[3] / 2


def _positions() -> dict[str, tuple[float, float, float, float]]:
    return {
        "FEAT-FAN": (80, 80, 220, 64),
        "FOOD-CHICKEN-WINGS": (640, 80, 240, 64),
        "FEAT-GRILL": (1280, 80, 220, 64),
        "HO-600": (80, 280, 220, 64),
        "UI-bceeb5ee203b5653": (360, 280, 240, 64),
        "UI-08c99a6325457bd0": (980, 220, 240, 64),
        "UI-849d589a2ed3546d": (980, 360, 240, 64),
        "CO-450": (1280, 280, 220, 64),
        "MAN-600@2": (80, 500, 220, 64),
        "MAN-450@1": (1280, 500, 220, 64),
        "MODE-CONVECTION": (640, 620, 240, 64),
    }


def _draw_nodes(
    fig: Fig, data: dict[str, Any], pos: dict[str, tuple[float, float, float, float]]
) -> dict[str, tuple[float, float, float, float]]:
    by_id = {n["id"]: n for n in data["nodes"]}
    boxes: dict[str, tuple[float, float, float, float]] = {}
    for nid, (x, y, w, h) in pos.items():
        node = by_id[nid]
        boxes[nid] = fig.box(
            x,
            y,
            w,
            h,
            icon=ICON[str(node["label"])],
            label=str(node["name"]),
            accent=node["label"] == "UseInstruction",
        )
    return boxes


def _draw_edges(fig: Fig, boxes: dict[str, tuple[float, float, float, float]]) -> None:
    def east(start: str, end: str) -> None:
        fig.arrow(*right(boxes[start]), *left(boxes[end]))

    def west(start: str, end: str) -> None:
        fig.arrow(*left(boxes[start]), *right(boxes[end]))

    def south(start: str, end: str) -> None:
        fig.arrow(*bottom(boxes[start]), *top(boxes[end]))

    def north(start: str, end: str) -> None:
        fig.arrow(*top(boxes[start]), *bottom(boxes[end]))

    north("HO-600", "FEAT-FAN")
    fig.midlabel(210, 200, "HAS_FEATURE")
    north("CO-450", "FEAT-GRILL")
    fig.midlabel(1410, 200, "HAS_FEATURE")

    south("HO-600", "MAN-600@2")
    fig.midlabel(210, 430, "HAS_MANUAL")
    south("CO-450", "MAN-450@1")
    fig.midlabel(1410, 430, "HAS_MANUAL")

    west("UI-bceeb5ee203b5653", "HO-600")
    fig.midlabel(330, 268, "FOR_APPLIANCE")
    east("UI-08c99a6325457bd0", "CO-450")
    east("UI-849d589a2ed3546d", "CO-450")
    fig.midlabel(1250, 268, "FOR_APPLIANCE")

    ho_use = boxes["UI-bceeb5ee203b5653"]
    ho_man = boxes["MAN-600@2"]
    ho_stated_x = _cx(ho_use) + HO_STATED_DX
    fig.polyline(
        [
            (ho_stated_x, ho_use[1] + ho_use[3]),
            (ho_stated_x, _cy(ho_man)),
            right(ho_man),
        ]
    )
    fig.midlabel(ho_stated_x, 430, "STATED_IN")

    co_hi = boxes["UI-08c99a6325457bd0"]
    co_lo = boxes["UI-849d589a2ed3546d"]
    man_co = boxes["MAN-450@1"]
    # Upper Compact Oven use: down into the gap, left, then along the manual mid-line.
    fig.polyline(
        [
            bottom(co_hi),
            (_cx(co_hi), co_hi[1] + co_hi[3] + 44),
            (CO_STATED_X, co_hi[1] + co_hi[3] + 44),
            (CO_STATED_X, _cy(man_co)),
            left(man_co),
        ]
    )
    # Lower Compact Oven use: clear space below the box.
    fig.polyline([bottom(co_lo), (_cx(co_lo), _cy(man_co)), left(man_co)])
    fig.midlabel(1100, 548, "STATED_IN")

    food = boxes["FOOD-CHICKEN-WINGS"]
    stem = (_cx(food), FOOD_RAIL_Y)
    fig.polyline([top(ho_use), (_cx(ho_use), FOOD_RAIL_Y), stem], arrow=False)
    fig.polyline([top(co_hi), (_cx(co_hi), FOOD_RAIL_Y), stem], arrow=False)
    # Lower use would otherwise climb through the upper box; detour left.
    fig.polyline(
        [
            top(co_lo),
            (_cx(co_lo), co_lo[1] - 12),
            (CO_FOOD_X, co_lo[1] - 12),
            (CO_FOOD_X, FOOD_RAIL_Y),
            stem,
        ],
        arrow=False,
    )
    fig.arrow(*stem, *bottom(food))
    fig.midlabel(800, 168, "FOR_FOOD")

    mode = boxes["MODE-CONVECTION"]
    mode_stem = (_cx(mode), MODE_RAIL_Y)
    fig.polyline([bottom(ho_use), (_cx(ho_use), MODE_RAIL_Y), mode_stem], arrow=False)
    # Upper use: down into the gap, left, then down to the shared rail.
    fig.polyline(
        [
            bottom(co_hi),
            (_cx(co_hi), co_hi[1] + co_hi[3] + 16),
            (CO_MODE_X, co_hi[1] + co_hi[3] + 16),
            (CO_MODE_X, MODE_RAIL_Y),
            mode_stem,
        ],
        arrow=False,
    )
    fig.polyline([bottom(co_lo), (_cx(co_lo), MODE_RAIL_Y), mode_stem], arrow=False)
    fig.arrow(*mode_stem, *top(mode))
    fig.midlabel(800, 568, "IN_MODE")


def draw(data: dict[str, Any]) -> None:
    pos = _positions()
    missing = [n["id"] for n in data["nodes"] if n["id"] not in pos]
    if missing:
        raise SystemExit(f"no layout position for nodes: {missing}")
    fig = Fig(1600, 780)
    boxes = _draw_nodes(fig, data, pos)
    _draw_edges(fig, boxes)
    fig.write("release-graph.svg")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-json", type=Path, default=None)
    parser.add_argument("--uri", default=_env("NEO4J_URI", "bolt://127.0.0.1:17687"))
    parser.add_argument("--user", default=_env("NEO4J_USER", "neo4j"))
    parser.add_argument("--password", default=_env("NEO4J_PASSWORD", "kgpoc-local-only"))
    parser.add_argument("--release", default="R0001")
    args = parser.parse_args()

    if args.from_json:
        data = json.loads(args.from_json.read_text(encoding="utf-8"))
    else:
        try:
            data = fetch_subgraph(args.uri, args.user, args.password, args.release)
            RESULTS.mkdir(parents=True, exist_ok=True)
            DEFAULT_JSON.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(f"wrote {DEFAULT_JSON}")
        except Exception as exc:
            if not DEFAULT_JSON.exists():
                raise
            print(f"live query failed ({exc}); using {DEFAULT_JSON}")
            data = json.loads(DEFAULT_JSON.read_text(encoding="utf-8"))

    draw(data)
    print("wrote", OUT / "release-graph.svg", OUT / "release-graph.png")


if __name__ == "__main__":
    main()
