"""Draw a release subgraph (use instructions and what they point to) from a live Neo4j query.

The figure has no title and no text on connectors. The box around the use instructions says they all belong to
Chicken wings in Convection mode; the arrows go from each instruction to its appliance and manual.
Written as light and dark SVG plus 2x PNG (see render_diagrams.py for the shared icon and font kit).

    uv run python scripts/render_release_graph.py
    uv run python scripts/render_release_graph.py --from-json results/r0001-convection-graph.json
    uv run python scripts/render_release_graph.py --sample    # the walkthrough graph (toaster-v1 seeded as R0001)

Two figures use this script: `release-graph` (demo data, Chicken wings in Convection) and `sample-graph` (the
walkthrough data, Bagel in Toast, plus the vocabulary nodes that no instruction points to).
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from neo4j import GraphDatabase

from visuals import output
from visuals.canvas import Box, Canvas
from visuals.theme import CARD_H, Theme

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
OUT = ROOT / "docs" / "images"
RESULTS = ROOT / "results"
DEFAULT_JSON = RESULTS / "r0001-convection-graph.json"
SAMPLE_JSON = RESULTS / "walkthrough" / "sample-graph.json"

DATA_QUERY = """
MATCH (food:Food {name: $food, release_id: $release_id})
MATCH (mode:Mode {name: $mode, release_id: $release_id})
MATCH (u:UseInstruction {release_id: $release_id})-[:FOR_FOOD]->(food)
MATCH (u)-[:IN_MODE]->(mode)
MATCH (u)-[:FOR_APPLIANCE]->(a:Appliance)
MATCH (u)-[:STATED_IN]->(m:Manual)
OPTIONAL MATCH (a)-[:HAS_FEATURE]->(f:Feature)
OPTIONAL MATCH (a)-[:HAS_MANUAL]->(m)
RETURN u, a, m, f, food, mode
"""

UNLINKED_QUERY = """
MATCH (n {release_id: $release_id})
WHERE (n:Food OR n:Mode) AND NOT ()-[:FOR_FOOD|IN_MODE]->(n)
RETURN labels(n)[0] AS label, n.name AS name
ORDER BY label, name
"""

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


def fetch_subgraph(
    uri: str,
    user: str,
    password: str,
    release_id: str,
    *,
    food: str = "Chicken wings",
    mode: str = "Convection",
    with_unlinked: bool = False,
) -> dict[str, Any]:
    driver = GraphDatabase.driver(uri, auth=(user, password))
    nodes: dict[str, dict[str, Any]] = {}
    edges: set[tuple[str, str, str]] = set()
    try:
        with driver.session() as session:
            for rec in session.run(DATA_QUERY, release_id=release_id, food=food, mode=mode):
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
            unlinked = (
                [{"label": r["label"], "name": r["name"]} for r in session.run(UNLINKED_QUERY, release_id=release_id)]
                if with_unlinked
                else None
            )
    finally:
        driver.close()
    captured = datetime.now(ZoneInfo("Asia/Calcutta")).strftime("%Y-%m-%d %H:%M %Z")
    out: dict[str, Any] = {
        "release_id": release_id,
        "captured_on": captured,
        "nodes": sorted(nodes.values(), key=lambda n: (str(n["label"]), str(n["id"]))),
        "edges": [{"start": s, "type": t, "end": e} for s, t, e in sorted(edges)],
    }
    if unlinked is not None:
        out["unlinked"] = unlinked
    return out


CARD_W = 200
ROW = 80
COL_FEATURE, W_FEATURE = 0, 168
COL_APPLIANCE, W_APPLIANCE = 208, 188
COL_CLUSTER, W_CLUSTER = 436, 232
COL_MANUAL, W_MANUAL = 708, 152


def _describe(release_id: str, food: str, mode: str, unlinked: list[dict[str, str]]) -> str:
    label = (
        f"In release {release_id}, every use instruction in the box is for {food} in {mode} mode. "
        "Each instruction points to its appliance and to the manual that states it. Appliances point to their features."
    )
    if unlinked:
        label += " Below the graph, the vocabulary nodes no instruction points to: "
        label += ", ".join(str(u["name"]) for u in unlinked) + "."
    return label


def _draw_vocabulary(c: Canvas, box: Box, unlinked: list[dict[str, str]]) -> None:
    c.cluster(box, "In the vocabulary, no instruction points to them", "vocabulary", dashed=True)
    x = box.x + 20
    for item in unlinked:
        icon = "food" if item["label"] == "Food" else "mode"
        x += c.pill(x, box.y + 40, str(item["name"]), icon, "neutral") + 8


def _draw_features(
    c: Canvas,
    appliances: dict[str, Box],
    links: dict[str, dict[str, list[str]]],
    nodes: dict[str, dict[str, Any]],
) -> None:
    for appliance, box in appliances.items():
        feats = links.get(appliance, {}).get("HAS_FEATURE", [])
        if len(feats) > 1:
            raise SystemExit(f"{appliance} has {len(feats)} features; the layout draws one")
        for feat in feats:
            fbox = Box(COL_FEATURE, box.y, W_FEATURE, CARD_H)
            c.card(fbox, nodes[feat]["name"], "feature", "neutral")
            c.arrow([(box.x, box.cy), (fbox.right, fbox.cy)])


def _build(data: dict[str, Any], t: Theme) -> Canvas:
    nodes: dict[str, dict[str, Any]] = {n["id"]: n for n in data["nodes"]}
    links: dict[str, dict[str, list[str]]] = {}
    for e in data["edges"]:
        links.setdefault(e["start"], {}).setdefault(e["type"], []).append(e["end"])

    def one(label: str) -> dict[str, Any]:
        found = [n for n in nodes.values() if n["label"] == label]
        if len(found) != 1:
            raise SystemExit(f"expected one {label} node, found {len(found)}")
        return found[0]

    unlinked: list[dict[str, str]] = data.get("unlinked", [])
    instructions = [n for n in nodes.values() if n["label"] == "UseInstruction"]
    instructions.sort(key=lambda n: (nodes[links[n["id"]]["FOR_APPLIANCE"][0]]["name"], str(n["name"])[::-1]))
    count = len(instructions)
    height = 60 + ROW * (count - 1) + CARD_H + 20
    width = COL_MANUAL + W_MANUAL
    extra = 24 + 84 if unlinked else 0  # room for the vocabulary box under the graph
    food_name, mode_name = one("Food")["name"], one("Mode")["name"]
    c = Canvas(width, height + extra, t, label=_describe(data["release_id"], food_name, mode_name, unlinked))
    cluster = Box(COL_CLUSTER, 0, W_CLUSTER, height)
    c.cluster(cluster, "")
    x = cluster.x + 16
    x += c.pill(x, 16, food_name, "food") + 8
    c.pill(x, 16, mode_name, "mode")

    rows = {n["id"]: Box(cluster.x + 16, 60 + i * ROW, CARD_W, CARD_H) for i, n in enumerate(instructions)}
    for n in instructions:
        c.card(rows[n["id"]], n["name"], "instruction", "accent")

    def groups(kind: str) -> list[tuple[str, list[str]]]:
        out: list[tuple[str, list[str]]] = []
        for n in instructions:
            target = links[n["id"]][kind][0]
            if out and out[-1][0] == target:
                out[-1][1].append(n["id"])
            else:
                out.append((target, [n["id"]]))
        return out

    def place(kind: str, col: float, w: float, icon: str, side: str) -> dict[str, Box]:
        boxes: dict[str, Box] = {}
        mid = (col + w + COL_CLUSTER) / 2 if side == "left" else (COL_CLUSTER + W_CLUSTER + col) / 2
        for target, members in groups(kind):
            cy = sum(rows[m].cy for m in members) / len(members)
            box = Box(col, cy - CARD_H / 2, w, CARD_H)
            boxes[target] = box
            c.card(box, nodes[target]["name"], icon, "neutral")
            for m in members:
                src = rows[m]
                edge = src.x if side == "left" else src.right
                end = box.right if side == "left" else box.x
                if abs(src.cy - box.cy) < 1:
                    pts = [(edge, src.cy), (end, box.cy)]
                else:
                    pts = [(edge, src.cy), (mid, src.cy), (mid, box.cy), (end, box.cy)]
                c.arrow(pts)
        return boxes

    appliances = place("FOR_APPLIANCE", COL_APPLIANCE, W_APPLIANCE, "appliance", "left")
    place("STATED_IN", COL_MANUAL, W_MANUAL, "manual", "right")
    _draw_features(c, appliances, links, nodes)
    if unlinked:
        _draw_vocabulary(c, Box(0, height + 24, width, 84), unlinked)
    return c


def draw(data: dict[str, Any], name: str = "release-graph") -> list[Path]:
    return output.write_themed(name, lambda t: _build(data, t), OUT)


def main_sample(args: argparse.Namespace) -> None:
    if args.from_json:
        data = json.loads(args.from_json.read_text(encoding="utf-8"))
    else:
        data = fetch_subgraph(
            args.uri, args.user, args.password, args.release, food="Bagel", mode="Toast", with_unlinked=True
        )
        SAMPLE_JSON.parent.mkdir(parents=True, exist_ok=True)
        SAMPLE_JSON.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {SAMPLE_JSON}")
    print("wrote", " ".join(str(p) for p in draw(data, "sample-graph")))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-json", type=Path, default=None)
    parser.add_argument("--uri", default=_env("NEO4J_URI", "bolt://127.0.0.1:17687"))
    parser.add_argument("--user", default=_env("NEO4J_USER", "neo4j"))
    parser.add_argument("--password", default=_env("NEO4J_PASSWORD", "kgpoc-local-only"))
    parser.add_argument("--release", default="R0001")
    parser.add_argument("--sample", action="store_true", help="draw the walkthrough graph (Bagel in Toast)")
    args = parser.parse_args()
    if args.sample:
        main_sample(args)
        return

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

    written = draw(data)
    print("wrote", " ".join(str(p) for p in written))


if __name__ == "__main__":
    main()
