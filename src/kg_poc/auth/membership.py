"""How current a user's groups are: as the access token says, or read live from the identity provider.

``token`` (the default) trusts the groups in the token. A removal then takes effect when the token expires (five
minutes in the demo realm) or the session ends. ``live`` reads the user's groups and enabled flag from Keycloak's
admin API through the ``kgpoc-sync`` service account, cached for a short time (``KG_MEMBERSHIP_TTL``), so a removal
or a disabled account takes effect within that time. If the live read fails, the question is refused (fail closed).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from kg_poc.auth.model import Identity, SignInRequiredError


@dataclass(frozen=True, slots=True)
class Membership:
    """A user's current standing: whether the account is enabled, and its group paths."""

    enabled: bool
    groups: frozenset[str]
    mode: str = "token"  # where the groups came from: "token" (the access token) or "live" (read from Keycloak)


class MembershipSource(Protocol):
    """Port: the current membership of a signed-in user."""

    def membership(self, identity: Identity) -> Membership:
        """Return the membership, or raise ``AuthError`` when it cannot be read."""
        ...


class TokenMembership:
    """The groups as the access token states them."""

    def membership(self, identity: Identity) -> Membership:
        """Return the token's groups."""
        return Membership(enabled=True, groups=identity.groups)


class CachedMembership:
    """Keeps each user's membership for ``ttl`` seconds. Safe to share between threads."""

    def __init__(self, source: MembershipSource, ttl: float, clock: Callable[[], float] = time.monotonic) -> None:
        """Wrap a source with a cache."""
        self._source = source
        self._ttl = ttl
        self._clock = clock
        self._cache: dict[str, tuple[float, Membership]] = {}
        self._lock = threading.Lock()

    def membership(self, identity: Identity) -> Membership:
        """Return the cached membership, reading it again once it is older than ``ttl``."""
        now = self._clock()
        with self._lock:
            hit = self._cache.get(identity.subject)
        if hit is not None and now - hit[0] < self._ttl:
            return hit[1]
        fresh = self._source.membership(identity)
        with self._lock:
            self._cache[identity.subject] = (now, fresh)
        return fresh


def current_membership(identity: Identity, source: MembershipSource) -> Membership:
    """The membership to use for a question, or ``SignInRequiredError`` when the account is disabled."""
    standing = source.membership(identity)
    if not standing.enabled:
        raise SignInRequiredError(f"the account '{identity.username}' is disabled in the identity provider")
    return standing


def current_groups(identity: Identity, source: MembershipSource) -> frozenset[str]:
    """The groups to use for a question, or ``SignInRequiredError`` when the account is disabled."""
    return current_membership(identity, source).groups
