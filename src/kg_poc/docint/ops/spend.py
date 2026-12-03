"""The spend cap: stop a run before any work starts when its estimated cost is over the limit.

The estimate is the cost per 1,000 pages that earlier ingests measured (see ``cost_per_1000_pages`` in the metrics)
times the pages the run is about to read. With no earlier ingest there is nothing to estimate from, so the run goes
ahead and says so; a cap is only as good as the history behind it.
"""

from __future__ import annotations

import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pypdf import PdfReader

from kg_poc.docint.corpus import CorpusEntry
from kg_poc.docint.ops.audit import AuditEvent
from kg_poc.docint.ops.metrics import measured_cost_per_1000_pages


class SpendCapError(Exception):
    """The estimated cost of a run is over the spend cap. Raised before any work starts."""


class PageCounter(Protocol):
    """Port: how many pages a file will have once it is read."""

    def pages(self, path: Path) -> int:
        """Return the page count (at least 1)."""


class CostRate(Protocol):
    """Port: what one page has cost so far."""

    def per_1000_pages(self) -> float | None:
        """Return US dollars per 1,000 pages, or None when nothing has been measured yet."""


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """What a run is expected to cost."""

    pages: int
    dollars: float | None  # None when no earlier ingest was measured
    per_1000_pages: float | None


class FilePageCounter:
    """Counts PDF pages and slides without reading the content; any other file counts as one page."""

    def pages(self, path: Path) -> int:
        """Return the page count of the file (at least 1)."""
        suffix = path.suffix.lower()
        try:
            if suffix == ".pdf":
                return max(1, len(PdfReader(path).pages))
            if suffix == ".pptx":
                with zipfile.ZipFile(path) as archive:
                    slides = [n for n in archive.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
                return max(1, len(slides))
        except Exception:  # noqa: BLE001 - a file that cannot be counted is estimated as one page, never an error
            return 1
        return 1


class AuditedCostRate:
    """The measured cost per 1,000 pages, from the ingests in the audit trail."""

    def __init__(self, events: Callable[[], Sequence[AuditEvent]], rate_per_cpu_hour: float) -> None:
        """Create the cost rate."""
        self._events = events
        self._rate = rate_per_cpu_hour

    def per_1000_pages(self) -> float | None:
        """Return US dollars per 1,000 pages over all earlier ingests, or None without any."""
        return measured_cost_per_1000_pages(self._events(), self._rate)


class SpendGuard:
    """Checks the estimated cost of a run against the cap before the run starts."""

    def __init__(self, cap: float | None, counter: PageCounter, rate: CostRate) -> None:
        """Create the guard. ``cap`` is in US dollars; None means no cap."""
        self._cap = cap
        self._counter = counter
        self._rate = rate

    @property
    def cap(self) -> float | None:
        """The limit in US dollars, or None."""
        return self._cap

    def estimate(self, entries: Sequence[CorpusEntry]) -> CostEstimate:
        """Estimate what reading these entries will cost."""
        pages = sum(self._counter.pages(e.path) for e in entries)
        rate = self._rate.per_1000_pages()
        return CostEstimate(pages, None if rate is None else rate * pages / 1000, rate)

    def check(self, entries: Sequence[CorpusEntry], what: str) -> CostEstimate:
        """Return the estimate, or raise SpendCapError when it is over the cap. Call this before any work."""
        found = self.estimate(entries)
        if self._cap is not None and found.dollars is not None and found.dollars > self._cap:
            raise SpendCapError(
                f"{what} stopped before it started: it would read about {found.pages} page(s), an estimated "
                f"${found.dollars:.6f} (earlier ingests cost ${found.per_1000_pages or 0.0:.6f} per 1,000 pages), "
                f"which is over the spend cap of ${self._cap:.6f}. Nothing was read or written. "
                "Raise KG_SPEND_CAP or read fewer files."
            )
        return found


class NoSpendCap(SpendGuard):
    """A guard that never stops a run, for code that builds services without a cap."""

    def __init__(self) -> None:
        """Create the guard with no cap."""
        super().__init__(None, FilePageCounter(), _NoRate())


class _NoRate:
    """A cost rate with no history."""

    def per_1000_pages(self) -> float | None:
        """Nothing measured."""
        return None
