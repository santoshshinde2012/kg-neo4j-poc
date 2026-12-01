"""Request rate limits, kept in memory per key (a user, or a client address before sign-in is checked)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable


class RateLimiter:
    """At most ``limit`` requests per ``window`` seconds for each key (a sliding window). Safe between threads."""

    def __init__(self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:
        """Create the limiter."""
        if limit < 1 or window <= 0:
            raise ValueError("the rate limit needs at least one request per window")
        self._limit = limit
        self._window = window
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> float:
        """Record a request; return 0 when it is allowed, else the seconds until the next one would be."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return max(0.001, self._window - (now - hits[0]))
            hits.append(now)
            if len(self._hits) > 10_000:  # forget idle keys so the table cannot grow without bound
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] >= self._window]:
                    del self._hits[k]
            return 0.0
