"""Small JSON-over-HTTP helpers for the identity provider, with timeouts and size limits. No token is ever logged."""

from __future__ import annotations

import json
import ssl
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
    """``Http`` on the standard library. Every call has a timeout; OSError is raised when nothing answers.

    ``ca_file`` is a PEM bundle that https certificates are checked against instead of the system trust store, for an
    issuer with a local certificate authority (the auth-prod profile). The host name is always checked.
    """

    def __init__(self, timeout: float = 10.0, ca_file: str | None = None) -> None:
        """Create the client."""
        self._timeout = timeout
        self._context = ssl.create_default_context(cafile=ca_file) if ca_file else None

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
            with urllib.request.urlopen(request, timeout=self._timeout, context=self._context) as response:  # noqa: S310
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
