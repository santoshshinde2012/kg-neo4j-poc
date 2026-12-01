"""One node style for every Neo4j Browser screenshot, and its GraSS files.

The capture scripts inject this table into the Browser, and the files in ``examples/neo4j-browser/`` (the ones a
reader imports with ``:style``) is written from the same table, so a label has the same colour in every picture and
in the Browser a reader opens. A test fails when the committed files differ from what this module writes.

    uv run python scripts/browser_style.py          # rewrite the GraSS files
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STYLE_DIR = ROOT / "examples" / "neo4j-browser"

Style = dict[str, dict[str, Any]]

# One colour per label, used everywhere. A caption is a property name, or "<type>" for the label name itself.
DOCUMENT_STYLES: Style = {
    "Document": {"color": "#4C8DFF", "size": 78, "captions": ["title", "version"]},
    "Section": {"color": "#94A3B8", "size": 58, "captions": ["title"]},
    "Chunk": {"color": "#FFD166", "size": 60, "captions": ["order"]},
    "Table": {"color": "#34C38F", "size": 58, "captions": ["<type>"]},
    "Figure": {"color": "#E879A6", "size": 58, "captions": ["<type>"]},
    "Mention": {"color": "#CBD5E1", "size": 56, "captions": ["name"]},
    "Entity": {"color": "#A78BFA", "size": 66, "captions": ["name"]},
    "Community": {"color": "#EF4444", "size": 84, "captions": ["title"]},
    "GraphRun": {"color": "#D3E8FF", "size": 46, "captions": ["id"]},
}
# The schema view draws one node per label, so its captions are the label names.
SCHEMA_STYLES: Style = {label: {**s, "captions": ["name"], "size": 84} for label, s in DOCUMENT_STYLES.items()}
# The whole graph has so many nodes that the small ones go without a caption: smaller circles keep them apart.
WHOLE_GRAPH_SIZES: Style = {
    "Chunk": {"size": 42},
    "Mention": {"size": 30},
    "Entity": {"size": 56},
    "Community": {"size": 70},
}
DOCUMENT_RELATIONS = (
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
    "HAS_CLAUSE",
    "HAS_OBLIGATION",
    "IN_COMMUNITY",
    "SUMMARIZES",
    "NEXT",
)
# The release workflow (docs/walkthrough.md) has its own labels: the appliance graph, its passages and the registry.
RELEASE_STYLES: Style = {
    "Appliance": {"color": "#4C8DFF", "size": 48, "captions": ["name"]},
    "Feature": {"color": "#E879A6", "size": 36, "captions": ["name"]},
    "Food": {"color": "#F5A524", "size": 36, "captions": ["name"]},
    "Mode": {"color": "#A78BFA", "size": 36, "captions": ["name"]},
    "Manual": {"color": "#94A3B8", "size": 36, "captions": ["version_id"]},
    "UseInstruction": {"color": "#34C38F", "size": 48, "captions": ["accessory", "temperature_text"]},
    "Alias": {"color": "#CBD5E1", "size": 38, "captions": ["key"]},
    "GraphArtifact": {"color": "#CBD5E1", "size": 38, "captions": ["release_id"]},
    "Passage": {"color": "#FFD166", "size": 66, "captions": ["passage_id"]},
    "PassageArtifact": {"color": "#CBD5E1", "size": 38, "captions": ["release_id"]},
    "Release": {"color": "#64748B", "size": 50, "captions": ["id"]},
    "ActivePointer": {"color": "#EF4444", "size": 50, "captions": ["release_id"]},
    "ReleaseEvent": {"color": "#CBD5E1", "size": 38, "captions": ["action"]},
}
RELEASE_SCHEMA_STYLES: Style = {label: {**s, "captions": ["name"], "size": 50} for label, s in RELEASE_STYLES.items()}
RELEASE_RELATIONS = ("NAMES", "HAS_FEATURE", "HAS_MANUAL", "FOR_APPLIANCE", "FOR_FOOD", "IN_MODE", "STATED_IN")
# Browser stores "size" where GraSS says "diameter" (about 1.87 times larger).
GRASS_DIAMETER = 1.87


def _caption(key: str) -> dict[str, str]:
    return {"type": "type"} if key == "<type>" else {"type": "property", "captionKey": key}


def styling_json(styles: Style, relations: tuple[str, ...], overrides: Style | None = None) -> str:
    """The Browser's own stored form of a style, to set before the page loads."""
    merged = {label: {**base, **(overrides or {}).get(label, {})} for label, base in styles.items()}
    node_styles = {
        label: {"color": s["color"], "size": s["size"], "captions": [_caption(k) for k in s["captions"]]}
        for label, s in merged.items()
    }
    return json.dumps(
        {
            "nodeStyles": json.dumps(node_styles),
            "relStyles": json.dumps({t: {"captions": [{"type": "type"}]} for t in relations}),
            "stylingPriorityOrder": json.dumps(list(styles)),
            "_persist": json.dumps({"version": 1, "rehydrated": True}),
        }
    )


def grass_text(styles: Style, relations: tuple[str, ...] = DOCUMENT_RELATIONS) -> str:
    """The same style as a GraSS file, which Neo4j Browser imports with `:style`."""
    blocks = []
    for label, s in styles.items():
        key = s["captions"][0]  # the Browser's GraSS import keeps one caption per label
        caption = "<type>" if key == "<type>" else "{" + key + "}"
        blocks.append(
            f'node.{label} {{\n  color: {s["color"]};\n  caption: "{caption}";\n'
            f"  diameter: {round(s['size'] * GRASS_DIAMETER)}px;\n}}\n"
        )
    blocks += [f"relationship.{t} {{\n  shaft-width: 1px;\n}}\n" for t in relations]
    return "\n".join(blocks)


FILES: dict[str, tuple[Style, tuple[str, ...]]] = {
    "documents.grass": (DOCUMENT_STYLES, DOCUMENT_RELATIONS),
    "documents-schema.grass": (SCHEMA_STYLES, DOCUMENT_RELATIONS),
    "release.grass": (RELEASE_STYLES, RELEASE_RELATIONS),
    "release-schema.grass": (RELEASE_SCHEMA_STYLES, RELEASE_RELATIONS),
}


def main() -> None:
    STYLE_DIR.mkdir(parents=True, exist_ok=True)
    for name, (styles, relations) in FILES.items():
        (STYLE_DIR / name).write_text(grass_text(styles, relations), encoding="utf-8")
        print("wrote", (STYLE_DIR / name).relative_to(ROOT))


if __name__ == "__main__":
    main()
