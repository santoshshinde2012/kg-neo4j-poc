"""Scripted end-to-end walk-through on made-up appliance manuals."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from kg_poc import presenters
from kg_poc.domain.questions import UseContext
from kg_poc.release.faults import StaleTemperatureFault

if TYPE_CHECKING:
    from kg_poc.composition import App

EU_WIRE_RACK = UseContext(region="EU", accessory="Wire rack")

QUESTIONS: tuple[tuple[str, str, UseContext], ...] = (
    ("graph answers 'which'", "Which appliances can cook Chicken wings in Convection mode?", UseContext()),
    (
        "a temperature without context is withheld",
        "Which appliances can cook Chicken wings in Convection mode, and at what temperature?",
        UseContext(),
    ),
    (
        "graph + passage joined, with citations",
        "Which appliances can cook Chicken wings in Convection mode, and at what temperature?",
        EU_WIRE_RACK,
    ),
    (
        "documents answer 'what does it say'",
        "What does the Home Oven 600 manual say about cleaning?",
        UseContext(),
    ),
    (
        "cross-page table, footnote kept",
        "Which appliances can cook Toast in Grill mode, and at what temperature?",
        UseContext(region="EU"),
    ),
    ("empty graph is not a 'no'", "Which appliances can cook Whole chicken in Rotisserie mode?", UseContext()),
    (
        "ambiguous name is shown, not guessed",
        "Which appliances can cook Chicken in Convection mode?",
        UseContext(),
    ),
)
TEMPERATURE_Q = "Which appliances can cook Chicken wings in Convection mode, and at what temperature?"


def _step(title: str) -> None:
    """Print a step heading."""
    print(f"\n==> {title}")


def run_demo(app: App, datasets: Path) -> int:
    """Run the guided demo and return the exit code."""
    _step("1/7 reset the POC database and create constraints and indexes")
    app.reset()
    app.releases.ensure_schema()
    print("ok")

    _step("2/7 seed dataset v1: build a candidate, validate it, switch the active pointer")
    first = app.releases.publish(datasets / "v1")
    print(presenters.ingest_report(first.build.report))
    print(presenters.candidate(first))
    if not first.activated:
        return 1

    _step("3/7 ask the sample questions against the active release")
    for n, (title, question, ctx) in enumerate(QUESTIONS, start=1):
        print(f"\n-- Q{n}: {title}  context={ctx}")
        print(app.composer.render(app.answerer.answer(question, ctx)))

    _step("4/7 a bad candidate: v2 with a stale graph fact (HO-600 keeps 200 °C, its revised manual says 190 °C)")
    bad = app.releases.publish(datasets / "v2", [StaleTemperatureFault("HO-600", "200")])
    print(presenters.candidate(bad))
    active = app.registry.active()
    print(f"active release is still {active.manifest.release_id if active else None}")
    print("\n-- inspecting the failed candidate directly (never served by default):")
    print(app.composer.render(app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK, bad.manifest.release_id)))

    _step("5/7 a good candidate: v2 (manual MAN-600 version 3 changes 200 °C to 190 °C), validate, switch")
    good = app.releases.publish(datasets / "v2")
    print(presenters.candidate(good))
    print(app.composer.render(app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK)))

    _step("6/7 roll back to the last good release")
    target, previous = app.releases.rollback()
    print(f"active release: {target} (was {previous})")
    print(app.composer.render(app.answerer.answer(TEMPERATURE_Q, EU_WIRE_RACK)))

    _step("7/7 release list and append-only history")
    print(presenters.releases(app.registry.list_releases()))
    print(presenters.history(app.registry.history()))
    return 0
