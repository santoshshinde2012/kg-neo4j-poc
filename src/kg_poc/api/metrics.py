"""Request and answer counters for the API, written in the Prometheus text format at ``/metrics``.

A small in-process registry with no extra dependency: per route template (never the raw path, so the label set
stays small), method and status, a request count and a duration histogram; and the answers by rung. Nothing about a
user, a token or a question is ever a label. Neo4j Community has no metrics endpoint of its own (that is an
Enterprise feature), so this is where a scraper reads the service's health over time.
"""

from __future__ import annotations

import threading
from collections import Counter, defaultdict

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)  # seconds
CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"


def _labels(**pairs: str) -> str:
    escaped = (f'{k}="{v.replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"' for k, v in pairs.items())
    return "{" + ",".join(escaped) + "}"


class ApiMetrics:
    """Thread-safe counters and histograms, rendered on demand."""

    def __init__(self) -> None:
        """Start every count at zero."""
        self._lock = threading.Lock()
        self._requests: Counter[tuple[str, str, str]] = Counter()
        self._buckets: dict[tuple[str, str], list[int]] = {}
        self._sums: defaultdict[tuple[str, str], float] = defaultdict(float)
        self._answers: Counter[str] = Counter()

    def request(self, method: str, route: str, status: int, seconds: float) -> None:
        """Record one finished request."""
        key = (method, route)
        with self._lock:
            self._requests[(method, route, str(status))] += 1
            counts = self._buckets.setdefault(key, [0] * (len(BUCKETS) + 1))
            for i, edge in enumerate(BUCKETS):
                if seconds <= edge:
                    counts[i] += 1
            counts[-1] += 1  # +Inf
            self._sums[key] += seconds

    def answer(self, rung: str) -> None:
        """Record one answer by its rung."""
        with self._lock:
            self._answers[rung] += 1

    def render(self) -> str:
        """The metrics in the Prometheus text exposition format."""
        with self._lock:
            lines = [
                "# HELP kgpoc_http_requests_total HTTP requests by method, route template and status.",
                "# TYPE kgpoc_http_requests_total counter",
            ]
            for (method, route, status), n in sorted(self._requests.items()):
                lines.append(f"kgpoc_http_requests_total{_labels(method=method, route=route, status=status)} {n}")
            lines += [
                "# HELP kgpoc_http_request_duration_seconds HTTP request duration by method and route template.",
                "# TYPE kgpoc_http_request_duration_seconds histogram",
            ]
            for (method, route), counts in sorted(self._buckets.items()):
                for edge, n in zip((*(f"{b:g}" for b in BUCKETS), "+Inf"), counts, strict=True):
                    labels = _labels(method=method, route=route, le=edge)
                    lines.append(f"kgpoc_http_request_duration_seconds_bucket{labels} {n}")
                labels = _labels(method=method, route=route)
                lines.append(f"kgpoc_http_request_duration_seconds_sum{labels} {self._sums[(method, route)]:.6f}")
                lines.append(f"kgpoc_http_request_duration_seconds_count{labels} {counts[-1]}")
            lines += [
                "# HELP kgpoc_answers_total Answers by rung of the answer ladder.",
                "# TYPE kgpoc_answers_total counter",
            ]
            for rung, n in sorted(self._answers.items()):
                lines.append(f"kgpoc_answers_total{_labels(rung=rung)} {n}")
        return "\n".join(lines) + "\n"
