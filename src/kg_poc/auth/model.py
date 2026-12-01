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
    "no token",
)


class SignInRequiredError(AuthError):
    """No usable sign-in: never signed in, signed out, or the session ended. The message says how to sign in."""


class LoginError(AuthError):
    """A login, refresh or sign-out exchange with the identity provider failed."""


@dataclass(frozen=True, slots=True)
class Tokens:
    """What a login returns. Kept only in the system credential store, never in a file or the environment."""

    access_token: str = field(repr=False)
    expires_at: float  # seconds since the epoch
    refresh_token: str = field(default="", repr=False)
    refresh_expires_at: float = 0.0  # 0 means the provider did not say

    def to_json(self) -> dict[str, object]:
        """The form kept in the credential store."""
        return {
            "access_token": self.access_token,
            "expires_at": self.expires_at,
            "refresh_token": self.refresh_token,
            "refresh_expires_at": self.refresh_expires_at,
        }

    @staticmethod
    def from_json(data: object) -> Tokens | None:
        """Read the stored form; None when it is damaged."""
        if not isinstance(data, dict) or not isinstance(data.get("access_token"), str):
            return None
        try:
            return Tokens(
                access_token=data["access_token"],
                expires_at=float(data.get("expires_at", 0)),
                refresh_token=str(data.get("refresh_token", "")),
                refresh_expires_at=float(data.get("refresh_expires_at", 0)),
            )
        except (TypeError, ValueError):
            return None


@dataclass(frozen=True, slots=True)
class DevicePrompt:
    """What the person must do to approve a device login: open the page and check the code."""

    verification_uri: str
    user_code: str
    verification_uri_complete: str = ""
    expires_in: int = 600
