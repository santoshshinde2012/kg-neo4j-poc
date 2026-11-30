"""Charts that carry their own data (DrawingML charts in Word, PowerPoint, Excel): read the numbers, not the picture."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.readers.xmlsafe import find_all, first, kids, local, text_of

_KINDS = {
    "barChart": "bar chart",
    "bar3DChart": "bar chart",
    "lineChart": "line chart",
    "line3DChart": "line chart",
    "pieChart": "pie chart",
    "pie3DChart": "pie chart",
    "doughnutChart": "doughnut chart",
    "areaChart": "area chart",
    "area3DChart": "area chart",
    "scatterChart": "scatter chart",
    "radarChart": "radar chart",
    "bubbleChart": "bubble chart",
    "stockChart": "stock chart",
}


def _pick(*options: ET.Element | None) -> ET.Element | None:
    """The first element that exists (an element with no children is still there, so no truth tests)."""
    return next((o for o in options if o is not None), None)


def _cache(parent: ET.Element | None) -> list[str]:
    """Read the cached values of a chart series."""
    if parent is None:
        return []
    cache = _pick(first(parent, "strCache"), first(parent, "numCache"))
    if cache is None:
        return []
    pts = {int(p.get("idx", "0")): text_of(p, "v") for p in kids(cache, "pt")}
    count_el = first(cache, "ptCount")
    count = int(count_el.get("val", str(len(pts)))) if count_el is not None else len(pts)
    return [pts.get(i, "") for i in range(count)]


def _number(text: str) -> float | None:
    """Parse a chart value, or return None."""
    try:
        return float(text)
    except ValueError:
        return None


def _title(chart: ET.Element) -> str:
    """Return the chart title."""
    title = first(chart, "title")
    return text_of(title, "t").strip() if title is not None else ""


def chart_block(chart_xml: ET.Element, page: int, parser: str) -> Block | None:
    """One figure block with the chart's title, type and data points; None when the chart has no cached numbers."""
    kind = next((_KINDS[local(e.tag)] for e in chart_xml.iter() if local(e.tag) in _KINDS), "chart")
    title = _title(chart_xml)
    series = list(find_all(chart_xml, "ser"))
    points: list[tuple[str, float]] = []
    names: list[str] = []
    for index, ser in enumerate(series, 1):
        tx = first(ser, "tx")
        name = (text_of(tx, "v").strip() if tx is not None else "") or f"Series {index}"
        names.append(name)
        labels = _cache(_pick(first(ser, "cat"), first(ser, "xVal")))
        values = _cache(_pick(first(ser, "val"), first(ser, "yVal")))
        for i, raw in enumerate(values):
            number = _number(raw)
            if number is None:
                continue
            label = labels[i] if i < len(labels) and labels[i] else str(i + 1)
            points.append((f"{name}: {label}" if len(series) > 1 else label, number))
    if not points:
        return None
    caption = f"{kind.capitalize()}" + (f" titled '{title}'" if title else "") + f" with {len(series)} series"
    if len(series) > 1:
        caption += f" ({', '.join(names)})"
    return Block(BlockKind.FIGURE, "", page=page, points=tuple(points), caption=caption + ".", parser=parser)
