"""Small JSON-over-HTTP helpers for the identity provider, with timeouts and size limits. No token is ever logged."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

MAX_BODY_BYTES = 1_000_000
USER_AGENT = "kgpoc-auth"


@dataclass(frozen=True, slots=True)
class Reply:
    """An HTTP status and its JSON body (an empty dict when the body was not JSON)."""

    status: int
    body: dict[str, Any]


class Http(Protocol):
    """The HTTP calls the sign-in adapters make; a fake in tests."""

    def get(self, url: str, *, headers: Mapping[str, str] | None = None) -> Reply:
        """GET a URL."""
        ...

    def post(self, url: str, form: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Reply:
        """POST a form."""
        ...


class UrllibHttp:
    """``Http`` on the standard library. Every call has a timeout; OSError is raised when nothing answers."""

    def __init__(self, timeout: float = 10.0) -> None:
        """Create the client."""
        self._timeout = timeout

    def get(self, url: str, *, headers: Mapping[str, str] | None = None) -> Reply:
        """GET a URL."""
        return self._send(urllib.request.Request(url, headers=self._headers(headers)))  # noqa: S310

    def post(self, url: str, form: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Reply:
        """POST a form."""
        data = urllib.parse.urlencode(dict(form)).encode()
        hdrs = {**self._headers(headers), "Content-Type": "application/x-www-form-urlencoded"}
        return self._send(urllib.request.Request(url, data=data, headers=hdrs, method="POST"))  # noqa: S310

    @staticmethod
    def _headers(extra: Mapping[str, str] | None) -> dict[str, str]:
        return {"Accept": "application/json", "User-Agent": USER_AGENT, **(extra or {})}

    def _send(self, request: urllib.request.Request) -> Reply:
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:  # noqa: S310 - URLs are checked
                return Reply(response.status, _json(response.read(MAX_BODY_BYTES)))
        except urllib.error.HTTPError as err:
            with err:
                return Reply(err.code, _json(err.read(MAX_BODY_BYTES)))


def _json(raw: bytes) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    if isinstance(data, list):
        return {"items": data}
    return data if isinstance(data, dict) else {}
