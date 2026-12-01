"""Ports of the sign-in layer. The adapters in ``kg_poc.adapters.auth`` implement them; tests use fakes."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from kg_poc.auth.model import Identity


class SigningKeys(Protocol):
    """The identity provider's public signing keys (a JSON Web Key Set), looked up by key id."""

    def key_for(self, kid: str) -> Mapping[str, Any] | None:
        """Return the JSON Web Key with this id, refreshing the set once when the id is unknown; None if absent."""
        ...


class TokenVerifier(Protocol):
    """Checks an access token and returns the identity it proves."""

    def verify(self, token: str) -> Identity:
        """Return the identity, or raise ``TokenRejectedError`` with the reason."""
        ...


class Clock(Protocol):
    """Seconds since the epoch, injectable so expiry and skew are testable."""

    def __call__(self) -> float:
        """Return the current time."""
        ...
