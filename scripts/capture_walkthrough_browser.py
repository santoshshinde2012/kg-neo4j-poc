"""Capture the walkthrough's Neo4j Browser screenshots from the live POC database.

Nothing is mocked: each shot runs a real Cypher query in the real Neo4j Browser (Playwright drives the installed
Google Chrome, headless, with software WebGL) and saves what the page shows. Relationship lines are real because every
graph query returns paths. Node colors and captions come from a fixed style set so the shots are readable.

Shots belong to a database state, because the release pointer changes during the walkthrough:

    seeded     after step 5: only R0001 exists (full graph, neighborhood, evidence, schema, search, "before")
    switched   after step 11: R0001 retired, R0002 failed, R0003 active (release views, "after")
    demo       after ./run.sh demo: the appliance sample of the project overview

    uv run --with playwright --with pillow python scripts/capture_walkthrough_browser.py --state seeded

A shot marked ``themed`` is taken twice, in the Browser's light theme and in its dark theme (``NAME-light.png`` and
``NAME-dark.png``); the others are single theme. All are saved as optimized 8-bit PNGs.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import browser_style
from localenv import env

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images" / "walkthrough"

VIEWPORT = {"width": 1440, "height": 900}  # table views
SCALE = 2
MARGIN = 44  # css pixels of canvas kept around the graph
STYLE_KEY = "nx.v1.nx.graphStyling"

QUERIES = ROOT / "examples" / "walkthrough" / "queries"

# Colors and captions per label come from scripts/browser_style.py, which also writes the GraSS files a reader imports.
# Other capture scripts replace this table for their own graph (they clear and refill it), so it is a copy.
NODE_STYLES: dict[str, dict[str, Any]] = dict(browser_style.RELEASE_STYLES)
REL_TYPES: tuple[str, ...] = browser_style.RELEASE_RELATIONS


def _query(name: str) -> str:
    return (QUERIES / f"{name}.cypher").read_text(encoding="utf-8").strip().rstrip(";")


@dataclass(frozen=True, slots=True)
class Target:
    http_url: str
    host: str
    user: str
    password: str


@dataclass(frozen=True, slots=True)
class Shot:
    name: str
    state: str
    query: str
    view: str = "graph"  # "graph" or "table"
    style: dict[str, dict[str, Any]] = field(default_factory=dict)  # label -> style keys to change for this shot
    layout: str = "force"  # "force" or "hierarchical"
    themed: bool = False  # True: one picture for the Browser's light theme and one for its dark theme
    size: tuple[int, int] = (1400, 1000)  # the browser window of a graph view; a big graph needs a big one


# Every shot is taken for the light and the dark theme. The graph views draw a path, so the relationship lines are real.
SHOTS: tuple[Shot, ...] = (
    Shot("browser-full-graph", "seeded", _query("view-full-graph"), themed=True),
    Shot("browser-appliance", "seeded", _query("view-appliance"), themed=True),
    Shot(
        "browser-instruction-evidence",
        "seeded",
        _query("view-instruction-evidence"),
        style={"Passage": {"captions": ["kind", "row"]}},
        themed=True,
    ),
    Shot("browser-evidence-table", "seeded", _query("view-evidence-table"), "table", themed=True),
    Shot(
        "browser-schema",
        "seeded",
        _query("view-schema"),
        style=dict(browser_style.RELEASE_SCHEMA_STYLES),
        themed=True,
    ),
    Shot("browser-search", "seeded", _query("view-search"), "table", themed=True),
    Shot("browser-active-before", "seeded", _query("view-active"), themed=True),
    Shot("browser-active-after", "switched", _query("view-active"), themed=True),
    Shot(
        "browser-releases",
        "switched",
        _query("view-releases"),
        style={
            "Appliance": {"captions": ["release_id"]},
            "UseInstruction": {"captions": ["temperature_text", "release_id"]},
        },
        themed=True,
    ),
    Shot("browser-registry", "switched", _query("view-registry"), "table", themed=True),
    Shot("browser-demo-graph", "demo", _query("view-demo-graph"), themed=True),
)

STATES = ("seeded", "switched", "demo")


def styling_json(overrides: dict[str, dict[str, Any]] | None = None) -> str:
    return browser_style.styling_json(NODE_STYLES, tuple(REL_TYPES), overrides)


def _dismiss(page: Any) -> None:
    for name in ("Dismiss", "Close"):
        button = page.get_by_role("button", name=name)
        if button.count() and button.first.is_visible():
            button.first.click()
            page.wait_for_timeout(300)


def _connect(page: Any, host: str, user: str, password: str) -> None:
    submit = page.get_by_test_id("connection-form-submit")
    if submit.count() == 0:
        return
    page.locator("input[name='hostname']").fill(host)
    page.locator("input[name='username']").fill(user)
    page.locator("input[name='password']").fill(password)
    submit.click()
    submit.wait_for(state="hidden", timeout=15_000)
    page.wait_for_timeout(1500)


def _collapse_sidebar(page: Any) -> None:
    toggle = page.locator("button[aria-label*='idebar' i]")
    if toggle.count():
        toggle.first.click()
        page.wait_for_timeout(500)


def _run(page: Any, query: str) -> None:
    editor = page.locator("div.cm-content").first
    editor.click()
    page.keyboard.press("Meta+A")
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(query)
    page.keyboard.press("Escape")
    page.get_by_test_id("run-button").first.click()
    try:
        page.get_by_text("Started streaming").first.wait_for(timeout=20_000)
    except Exception:  # Playwright timeouts and errors: keep a screenshot for debugging, then re-raise
        page.screenshot(path=str(OUT / "failure-debug.png"))
        raise
    page.wait_for_timeout(3500)  # let the force layout settle


def _fit(page: Any) -> None:
    fit = page.get_by_role("button", name="Zoom to fit")
    if fit.count() and fit.first.is_visible():
        fit.first.click()
    page.keyboard.press("Escape")
    page.mouse.move(4, 4)
    page.wait_for_timeout(1200)


def _clip(page: Any) -> dict[str, float]:
    """From the query editor down to the first result's status line (the welcome frame below is left out)."""
    editor = page.locator("div.cm-editor").first.bounding_box()
    status = page.get_by_text("Started streaming").first.bounding_box()
    viewport = page.viewport_size
    if editor is None or status is None or viewport is None:
        raise SystemExit("could not locate the Neo4j Browser editor and the result status line")
    left = max(editor["x"] - 16, 0)
    top = max(editor["y"] - 4, 0)
    bottom = min(status["y"] + status["height"] + 12, viewport["height"])
    return {"x": left, "y": top, "width": viewport["width"] - left, "height": bottom - top}


def _optimize(path: Path) -> None:
    from PIL import Image  # noqa: PLC0415

    with Image.open(path) as img:
        quantized = img.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        quantized.save(path, optimize=True)


_OVERLAYS = ("Toggle graph details panel", "Select gesture", "Zoom in", "Zoom out", "Zoom to fit", "Select layout")


def _canvas_box(page: Any) -> dict[str, float]:
    box = page.locator("canvas").first.bounding_box()
    if box is None:
        raise SystemExit("could not find the graph canvas")
    return dict(box)


def _choose_layout(page: Any, layout: str) -> None:
    if layout != "hierarchical":
        return
    page.get_by_role("button", name="Select layout").click()
    page.get_by_text("Hierarchical layout").first.click()
    page.wait_for_timeout(1500)


def _settle(page: Any, box: dict[str, float]) -> bytes:
    """Wait until two looks at the canvas, half a second apart, are the same (the force layout has stopped)."""
    clip = {"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"]}
    last = page.screenshot(clip=clip)
    for _ in range(24):
        page.wait_for_timeout(500)
        now = page.screenshot(clip=clip)
        if now == last:
            return bytes(now)
        last = now
    return bytes(last)


def _mask_overlays(page: Any, box: dict[str, float]) -> list[tuple[float, float, float, float]]:
    """The Browser's controls drawn over the canvas, as boxes relative to the canvas, to paint over."""
    out = []
    for name in _OVERLAYS:
        button = page.get_by_role("button", name=name)
        if button.count() == 0 or not button.first.is_visible():
            continue
        b = button.first.bounding_box()
        if b is None:
            continue
        out.append(
            (
                b["x"] - box["x"] - 14,
                b["y"] - box["y"] - 14,
                b["x"] - box["x"] + b["width"] + 14,
                b["y"] - box["y"] + b["height"] + 14,
            )
        )
    return out


def _graph_only(png: bytes, masks: list[tuple[float, float, float, float]], path: Path) -> None:
    """Paint over the controls, then crop to the graph with an even margin."""
    import io  # noqa: PLC0415

    from PIL import Image, ImageChops, ImageDraw  # noqa: PLC0415

    img = Image.open(io.BytesIO(png)).convert("RGB")
    background = img.getpixel((6, 6))
    draw = ImageDraw.Draw(img)
    for x0, y0, x1, y1 in masks:
        draw.rectangle((x0 * SCALE, y0 * SCALE, x1 * SCALE, y1 * SCALE), fill=background)
    edge = 6 * SCALE  # the canvas draws a hairline along its border; it is not part of the graph
    for rect in (
        (0, 0, img.width, edge),
        (0, img.height - edge, img.width, img.height),
        (0, 0, edge, img.height),
        (img.width - edge, 0, img.width, img.height),
    ):
        draw.rectangle(rect, fill=background)
    diff = (
        ImageChops.difference(img, Image.new("RGB", img.size, background))
        .convert("L")
        .point(lambda v: 255 if v > 14 else 0)
    )
    bbox = diff.getbbox()
    if bbox is None:
        raise SystemExit(f"the graph for {path.name} is empty")
    pad = MARGIN * SCALE
    left, top = max(bbox[0] - pad, 0), max(bbox[1] - pad, 0)
    right, bottom = min(bbox[2] + pad, img.width), min(bbox[3] + pad, img.height)
    img.crop((left, top, right, bottom)).save(path)


def _open(browser: Any, shot: Shot, target: Target, theme: str, viewport: dict[str, int]) -> Any:
    """Open the Browser, connect and run the query. The Browser sometimes answers "No active database" right after a
    connect; one fresh start is tried before the failure (and its debug screenshot) is raised."""
    for attempt in (1, 2):
        context = browser.new_context(viewport=viewport, device_scale_factor=SCALE, color_scheme=theme)
        context.add_init_script(f"window.localStorage.setItem({STYLE_KEY!r}, {styling_json(shot.style)!r});")
        page = context.new_page()
        try:
            page.goto(target.http_url, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(2500)
            _connect(page, target.host, target.user, target.password)
            _dismiss(page)
            _collapse_sidebar(page)
            _run(page, shot.query)
            _dismiss(page)
        except Exception:  # Playwright timeouts and errors: start again once, then raise
            context.close()
            if attempt == 2:
                raise
        else:
            return page
    raise AssertionError("unreachable")


def _shoot(browser: Any, shot: Shot, target: Target, *, debug: bool) -> None:
    """One shot in a fresh browser context per theme, so its node styling (set before the page loads) is its own.

    A graph view is the canvas alone, cropped to the graph, in a fixed viewport at 2x; a table view is the Browser's
    result frame. The node counts a reader wants are in the document, beside the picture, and come from the same query.
    """
    if shot.view == "table":
        for theme in ("light", "dark") if shot.themed else ("light",):
            page = _open(browser, shot, target, theme, VIEWPORT)
            page.get_by_role("tab", name="Table").first.click()
            page.wait_for_timeout(800)
            path = OUT / f"{shot.name}-{theme}.png" if shot.themed else OUT / f"{shot.name}.png"
            page.screenshot(path=str(path), clip=_clip(page))
            _optimize(path)
            print(f"wrote {path.relative_to(ROOT)}")
            page.context.close()
        return
    for theme in ("light", "dark") if shot.themed else ("light",):
        page = _open(browser, shot, target, theme, {"width": shot.size[0], "height": shot.size[1]})
        page.get_by_role("button", name="Toggle graph details panel").click()
        page.wait_for_timeout(600)
        _choose_layout(page, shot.layout)
        _fit(page)
        box = _canvas_box(page)
        png = _settle(page, box)
        masks = _mask_overlays(page, box)
        name = f"{shot.name}-{theme}" if shot.themed else shot.name
        path = OUT / f"{name}.png"
        _graph_only(png, masks, path)
        if debug:
            page.screenshot(path=str(OUT / f"{name}-debug.png"))
        _optimize(path)
        print(f"wrote {path.relative_to(ROOT)}")
        page.context.close()


def capture(state: str, names: set[str] | None, target: Target, *, debug: bool) -> None:
    from playwright.sync_api import sync_playwright  # noqa: PLC0415

    shots = [s for s in SHOTS if s.state == state and (names is None or s.name in names)]
    OUT.mkdir(parents=True, exist_ok=True)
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
        for shot in shots:
            _shoot(browser, shot, target, debug=debug)
        browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", choices=STATES, required=True)
    parser.add_argument("--only", help="comma separated shot names")
    parser.add_argument("--http-url", default=f"http://127.0.0.1:{env('NEO4J_HTTP_PORT', '17474')}/browser/")
    parser.add_argument("--host", default=f"127.0.0.1:{env('NEO4J_BOLT_PORT', '17687')}")
    parser.add_argument("--user", default=env("NEO4J_USER", "neo4j"))
    parser.add_argument("--password", default=env("NEO4J_PASSWORD", "kgpoc-local-only"))
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    names = set(args.only.split(",")) if args.only else None
    capture(args.state, names, Target(args.http_url, args.host, args.user, args.password), debug=args.debug)


if __name__ == "__main__":
    main()
