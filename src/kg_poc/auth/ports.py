"""Ports of the sign-in layer. The adapters in ``kg_poc.adapters.auth`` implement them; tests use fakes."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol

from kg_poc.auth.model import DevicePrompt, Identity, Tokens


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


class TokenStore(Protocol):
    """Keeps the signed-in tokens between commands (the macOS Keychain in practice)."""

    def load(self) -> Tokens | None:
        """Return the stored tokens, or None."""
        ...

    def save(self, tokens: Tokens) -> None:
        """Store the tokens, replacing any earlier ones."""
        ...

    def clear(self) -> None:
        """Forget the tokens. Clearing an empty store is not an error."""
        ...


class LoginFlow(Protocol):
    """The identity provider's login endpoints."""

    def device(self, show: Callable[[DevicePrompt], None]) -> Tokens:
        """Run the device code login: ``show`` tells the person where to approve; this waits until they do."""
        ...

    def browser(self, show: Callable[[str], None]) -> Tokens:
        """Run the authorization code login with PKCE on a loopback redirect; ``show`` gets the URL to open."""
        ...

    def refresh(self, refresh_token: str) -> Tokens:
        """Exchange a refresh token for new tokens, or raise ``LoginError``."""
        ...

    def revoke(self, refresh_token: str) -> None:
        """End the session the refresh token belongs to."""
        ...
