"""Fault injectors for demonstrating and testing the release gate. They transform a build; nothing else changes."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from kg_poc.ingest.pipeline import BuildResult


class BuildFault(Protocol):
    @property
    def name(self) -> str: ...

    def apply(self, build: BuildResult) -> BuildResult: ...


class DropPassagesFault:
    """Simulates an index sync that silently skipped one document."""

    def __init__(self, doc_id: str) -> None:
        self._doc_id = doc_id
        self.name = f"drop-passages:{doc_id}"

    def apply(self, build: BuildResult) -> BuildResult:
        kept = tuple(p for p in build.passages if not p.evidence.doc_version_id.startswith(f"{self._doc_id}@"))
        return replace(build, passages=kept)


class StaleRateFault:
    """Simulates one graph fact that no longer matches its passage (for example a stale extraction cache).

    Changes the rate on the product's first instruction in source order; every other assertion is untouched.
    """

    def __init__(self, product_id: str, rate_text: str) -> None:
        self._product_id = product_id
        self._rate = rate_text
        self.name = f"stale-rate:{product_id}:{rate_text}"

    def apply(self, build: BuildResult) -> BuildResult:
        targets = sorted(
            (u for u in build.batch.instructions if u.product_id == self._product_id),
            key=lambda u: (u.evidence.doc_version_id, u.evidence.page, u.evidence.row or 0),
        )
        if not targets:
            raise ValueError(f"stale-rate: no instruction for product {self._product_id}")
        target = targets[0].assertion_id
        changed = tuple(
            replace(u, rate_text=self._rate, rate_value=float(self._rate)) if u.assertion_id == target else u
            for u in build.batch.instructions
        )
        return replace(build, batch=replace(build.batch, instructions=changed))


def parse_fault(spec: str) -> BuildFault:
    kind, _, rest = spec.partition(":")
    if kind == "drop-passages" and rest:
        return DropPassagesFault(rest)
    if kind == "stale-rate" and rest.count(":") == 1:
        product, rate = rest.split(":")
        float(rate)
        return StaleRateFault(product, rate)
    raise ValueError(f"unknown fault '{spec}'. Use drop-passages:<DOC_ID> or stale-rate:<PRODUCT_ID>:<RATE>")
