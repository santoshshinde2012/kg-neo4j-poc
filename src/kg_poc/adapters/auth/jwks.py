"""The identity provider's signing keys, fetched from its JWKS endpoint and cached.

Keys are kept for ``ttl`` seconds. An unknown key id (the provider rotated its keys) triggers one refresh, at most
once per ``min_refresh`` seconds, so a stream of tokens with made-up key ids cannot flood the provider.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlparse

from kg_poc.auth.model import AuthError

Fetch = Callable[[str, float], bytes]
MAX_JWKS_BYTES = 1_000_000
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


def check_url(url: str, what: str) -> str:
    """Return the URL when it is https, or http on this machine; raise ``ValueError`` otherwise."""
    parts = urlparse(url)
    if parts.scheme == "https" and parts.hostname:
        return url
    if parts.scheme == "http" and (parts.hostname or "") in LOOPBACK:
        return url
    raise ValueError(f"{what} must be an https address, or http on 127.0.0.1 (got '{url}')")


def http_fetch(url: str, timeout: float) -> bytes:
    """GET a URL and return the body (at most ``MAX_JWKS_BYTES``)."""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})  # noqa: S310 - checked by check_url
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        body: bytes = response.read(MAX_JWKS_BYTES + 1)
    if len(body) > MAX_JWKS_BYTES:
        raise ValueError("the key set is too large")
    return body


class HttpSigningKeys:
    """A cached JSON Web Key Set from an https (or loopback http) URL. Safe to share between threads."""

    def __init__(
        self,
        url: str | Callable[[], str],
        *,
        ttl: float = 300.0,
        min_refresh: float = 30.0,
        timeout: float = 5.0,
        fetch: Fetch = http_fetch,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Create the key cache. ``url`` may be a function (read from discovery); nothing is fetched before a token."""
        self._url_source = url if callable(url) else (lambda: url)
        if isinstance(url, str):
            check_url(url, "the JWKS URL")
        self._ttl = ttl
        self._min_refresh = min_refresh
        self._timeout = timeout
        self._fetch = fetch
        self._clock = clock
        self._keys: dict[str, Mapping[str, Any]] = {}
        self._fetched_at: float | None = None
        self._attempted_at: float | None = None
        self._lock = threading.Lock()

    def key_for(self, kid: str) -> Mapping[str, Any] | None:
        """Return the key with this id; refresh when the cache is old or the id is unknown (rate limited)."""
        with self._lock:
            now = self._clock()
            stale = self._fetched_at is None or now - self._fetched_at >= self._ttl
            unknown = kid not in self._keys
            may_refresh = self._attempted_at is None or now - self._attempted_at >= self._min_refresh
            if (stale and may_refresh) or (unknown and may_refresh):
                self._refresh(now, keep_old=not stale)
            return self._keys.get(kid)

    def _refresh(self, now: float, *, keep_old: bool) -> None:
        self._attempted_at = now
        url = "the identity provider"
        try:
            url = check_url(self._url_source(), "the JWKS URL")
            data = json.loads(self._fetch(url, self._timeout))
        except (OSError, ValueError, AuthError) as exc:
            if keep_old and self._keys:
                return  # the provider is unreachable: keep the keys we have until they go stale
            raise AuthError(f"could not read the signing keys from {url}: {exc}") from exc
        keys = data.get("keys") if isinstance(data, dict) else None
        if not isinstance(keys, list):
            raise AuthError(f"{url} did not return a JSON Web Key Set")
        self._keys = {
            str(k["kid"]): k for k in keys if isinstance(k, dict) and k.get("kid") and k.get("use", "sig") == "sig"
        }
        self._fetched_at = now
