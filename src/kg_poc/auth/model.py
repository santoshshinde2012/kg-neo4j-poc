"""The signed-in identity and the reasons a token is refused."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Identity:
    """Who a valid access token says the caller is. It holds no token text."""

    subject: str  # the stable user id (``sub``)
    username: str  # ``preferred_username``, the name the access rules use for ``user:`` entries
    groups: frozenset[str] = frozenset()  # full group paths such as ``/procurement``
    issuer: str = ""
    client: str = ""  # ``azp``: the client the token was issued to
    session: str = ""  # ``sid``: the sign-in session
    token_id: str = ""  # ``jti``
    expires_at: int = 0  # ``exp``, seconds since the epoch


class AuthError(Exception):
    """Sign-in failed or is needed. The message says what to do; it never contains a token or a secret."""


@dataclass(slots=True)
class TokenRejectedError(AuthError):
    """A token failed one check. ``reason`` is one short phrase from ``REASONS``."""

    reason: str
    detail: str = field(default="")

    def __post_init__(self) -> None:
        """Set the exception message."""
        Exception.__init__(self, f"token rejected: {self.reason}" + (f" ({self.detail})" if self.detail else ""))


REASONS = (
    "malformed",
    "algorithm not allowed",
    "unknown signing key",
    "bad signature",
    "wrong issuer",
    "wrong audience",
    "expired",
    "not yet valid",
    "issued in the future",
    "wrong token type",
    "wrong client",
    "missing claim",
)
