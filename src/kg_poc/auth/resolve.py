"""Who is asking, as the access rules see it: from a checked identity, or as stated in offline and dev mode."""

from __future__ import annotations

from collections.abc import Iterable

from kg_poc.auth.membership import MembershipSource, current_membership
from kg_poc.auth.model import Identity
from kg_poc.auth.principals import PrincipalMap
from kg_poc.docint.access import Requester

TOKEN = "token"  # noqa: S105 - the basis name, not a secret
STATED = "stated"


def requester_for(
    identity: Identity, principals: PrincipalMap, groups: Iterable[str] | None = None, membership: str = TOKEN
) -> Requester:
    """The requester a checked identity proves. ``groups`` overrides the token's paths (a live membership read)."""
    mapped = principals.map(identity.groups if groups is None else groups)
    caller = f"{identity.username} (id {identity.subject}"
    caller += f", client {identity.client}" if identity.client else ""
    caller += f", session {identity.session})" if identity.session else ")"
    return Requester.of(identity.username, mapped.groups, caller=caller, basis=TOKEN, membership=membership)


def current_requester(identity: Identity, source: MembershipSource, principals: PrincipalMap) -> Requester:
    """The requester of a checked identity with its current groups, or ``SignInRequiredError`` if it is disabled.

    The command line and the HTTP API both use this, so a signed-in user is matched the same way everywhere.
    """
    standing = current_membership(identity, source)
    return requester_for(identity, principals, groups=standing.groups, membership=standing.mode)


def stated_requester(user: str, groups: Iterable[str], local_account: str) -> Requester:
    """A requester typed on the command line: not proven, labeled as such in the audit trail."""
    return Requester.of(user, groups, caller=f"local account {local_account}", basis=STATED)
