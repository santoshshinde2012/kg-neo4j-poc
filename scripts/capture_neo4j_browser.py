"""Capture a Neo4j Browser screenshot of the release-scoped sample graph.

Needs a running demo database (`./run.sh up`, then `./run.sh demo` or `./run.sh seed`)
and Google Chrome. Playwright drives the installed Chrome channel and does not
download a browser.

    uv run --with playwright python scripts/capture_neo4j_browser.py
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"

QUERY = (
    "MATCH (food:Food {name: 'Chicken wings', release_id: 'R0001'})\n"
    "MATCH (mode:Mode {name: 'Convection', release_id: 'R0001'})\n"
    "MATCH p = (u:UseInstruction {release_id: 'R0001'})-[:FOR_FOOD|IN_MODE|FOR_APPLIANCE|STATED_IN]->()\n"
    "WHERE (u)-[:FOR_FOOD]->(food) AND (u)-[:IN_MODE]->(mode)\n"
    "RETURN p"
)


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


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


def _close_welcome(page: Any) -> None:
    if page.get_by_text(":welcome").count() == 0:
        return
    close = page.locator("button[aria-label='Remove frame']")
    if close.count():
        close.last.click()
        page.wait_for_timeout(400)


def _run_query(page: Any) -> None:
    editor = page.locator("div.cm-content").first
    editor.click()
    page.keyboard.press("Meta+A")
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(QUERY)
    page.keyboard.press("Escape")
    page.get_by_test_id("run-button").first.click()
    page.locator("[data-testid='nvl-c2d-canvas']").wait_for(timeout=15_000)
    page.wait_for_timeout(2000)


def _fit_graph(page: Any) -> None:
    fit = page.get_by_role("button", name="Zoom to fit")
    if fit.count() and fit.first.is_visible():
        fit.first.click()
    page.keyboard.press("Escape")
    page.mouse.move(4, 4)
    page.wait_for_timeout(800)


def _stream_clip(page: Any) -> dict[str, float]:
    """Crop to the query editor and the graph result, leaving out the empty favorites sidebar."""
    editor = page.locator("div.cm-editor").first.bounding_box()
    canvas = page.locator("[data-testid='nvl-c2d-canvas']").first.bounding_box()
    viewport = page.viewport_size
    if editor is None or canvas is None or viewport is None:
        raise SystemExit("could not locate the Neo4j Browser editor and graph canvas")
    left = max(editor["x"] - 24, 0)
    top = max(editor["y"] - 6, 0)
    bottom = min(canvas["y"] + canvas["height"] + 38, viewport["height"])
    return {"x": left, "y": top, "width": viewport["width"] - left, "height": bottom - top}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--http-url",
        default=f"http://127.0.0.1:{_env('NEO4J_HTTP_PORT', '17474')}/browser/",
        help="Neo4j Browser URL",
    )
    parser.add_argument("--host", default=f"127.0.0.1:{_env('NEO4J_BOLT_PORT', '17687')}")
    parser.add_argument("--user", default=_env("NEO4J_USER", "neo4j"))
    parser.add_argument("--password", default=_env("NEO4J_PASSWORD", "kgpoc-local-only"))
    parser.add_argument("--out", type=Path, default=OUT / "neo4j-browser.png")
    parser.add_argument("--debug", action="store_true", help="also write a *-debug.png of the raw page")
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright  # noqa: PLC0415

    args.out.parent.mkdir(parents=True, exist_ok=True)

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
        context = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        page = context.new_page()
        page.goto(args.http_url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(2000)
        _connect(page, args.host, args.user, args.password)
        _dismiss(page)
        _close_welcome(page)
        _run_query(page)
        _dismiss(page)
        _fit_graph(page)
        page.screenshot(path=str(args.out), clip=_stream_clip(page))
        if args.debug:
            page.screenshot(path=str(args.out.with_name(args.out.stem + "-debug.png")), full_page=True)
        browser.close()

    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
