"""Who may read what.

A document carries the access rules captured at intake (see ``acl``). This module turns those rules and a requester
(a user and the groups the user belongs to) into the set of documents the requester may see. Everything that reads
the corpus for a question asks for that set first; whatever is not in it is never searched, walked, counted or
summarized. The default is to deny: an unlabeled document and a question without a requester see nothing.

Rules in a document's access list that grant access:

* ``group:NAME``: members of the group.
* ``user:NAME``: that user.
* ``public``: any identified requester.

Other entries, such as ``fs-owner:alice`` and ``fs-mode:-rw-r--r--``, are facts about the file on disk. They are kept
and shown, but they do not grant access.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

from kg_poc.docint.ports import DocReader

PUBLIC = "public"
GROUP_PREFIX = "group:"
USER_PREFIX = "user:"


@dataclass(frozen=True, slots=True)
class Requester:
    """Who is asking: a user and the groups the user belongs to.

    ``user`` and ``groups`` are what the access rules are matched against (who the question is asked as). ``caller``
    and ``basis`` are for the audit trail only: who actually asked, and how that was established (for example a
    checked sign-in, or a name typed on the command line). The rules never read them.
    """

    user: str
    groups: frozenset[str] = frozenset()
    caller: str = ""
    basis: str = ""
    membership: str = ""  # for a sign-in: where the groups came from ("token" or "live"), for the audit trail

    @classmethod
    def of(
        cls, user: str, groups: Iterable[str] = (), *, caller: str = "", basis: str = "", membership: str = ""
    ) -> Requester:
        """Build a requester from raw text, dropping blanks."""
        clean = frozenset(g.strip() for g in groups if g.strip())
        return cls(user.strip(), clean, caller.strip(), basis.strip(), membership.strip())


def rules_in(acl: Iterable[str]) -> tuple[str, ...]:
    """The entries of an access list that can grant access (the label of the document)."""
    return tuple(a for a in acl if a == PUBLIC or a.startswith((GROUP_PREFIX, USER_PREFIX)))


class AccessPolicy(Protocol):
    """Port for the policy that decides whether a requester may read a document with these access rules."""

    def allows(self, requester: Requester | None, acl: Sequence[str]) -> bool:
        """Return whether the requester may read a document with this access list."""
        ...


class AclPolicy:
    """Deny by default: access needs a requester and a matching rule on the document."""

    def allows(self, requester: Requester | None, acl: Sequence[str]) -> bool:
        """Return whether the requester may read a document with this access list."""
        if requester is None or not requester.user:
            return False
        for rule in rules_in(acl):
            if rule == PUBLIC:
                return True
            if rule.startswith(GROUP_PREFIX) and rule[len(GROUP_PREFIX) :] in requester.groups:
                return True
            if rule.startswith(USER_PREFIX) and rule[len(USER_PREFIX) :] == requester.user:
                return True
        return False


class OpenPolicy:
    """Allows everything. For tests and tools that run outside any access layer; the composition root never uses it."""

    def allows(self, requester: Requester | None, acl: Sequence[str]) -> bool:  # noqa: ARG002
        """Return whether the requester may read a document with this access list."""
        return True


class AccessAuditor(Protocol):
    """Port for recording what was withheld. It receives ids only, never text."""

    def denied(self, requester: Requester | None, kind: str, ids: Sequence[str]) -> None:
        """Record that these items (documents, facts, communities) were withheld from the requester."""


class NullAccessAuditor:
    """Records nothing."""

    def denied(self, requester: Requester | None, kind: str, ids: Sequence[str]) -> None:  # noqa: ARG002
        """Record that these items were withheld from the requester."""
        return


class Scope:
    """What one requester may read for one question, and where to report what was withheld."""

    __slots__ = ("_auditor", "allowed", "denied", "requester")

    def __init__(
        self,
        requester: Requester | None,
        allowed: frozenset[str],
        denied: frozenset[str],
        auditor: AccessAuditor | None = None,
    ) -> None:
        """Create the scope."""
        self.requester = requester
        self.allowed = allowed
        self.denied = denied
        self._auditor: AccessAuditor = auditor or NullAccessAuditor()

    @classmethod
    def nothing(cls) -> Scope:
        """The scope that sees nothing. It is the default wherever a scope is optional."""
        return cls(None, frozenset(), frozenset())

    def permits(self, doc_id: str) -> bool:
        """Return whether the requester may read this document."""
        return doc_id in self.allowed

    def deny(self, kind: str, ids: Iterable[str]) -> None:
        """Report items that were withheld (by id; the audit trail never receives their content)."""
        withheld = sorted(set(ids))
        if withheld:
            self._auditor.denied(self.requester, kind, withheld)


class AccessGuard:
    """Builds the scope of a requester from the access rules stored with every document."""

    def __init__(self, docs: DocReader, policy: AccessPolicy, auditor: AccessAuditor | None = None) -> None:
        """Create the access guard."""
        self._docs = docs
        self._policy = policy
        self._auditor: AccessAuditor = auditor or NullAccessAuditor()

    def scope(self, requester: Requester | None) -> Scope:
        """The documents this requester may read. Denied documents are reported by id."""
        allowed: set[str] = set()
        denied: set[str] = set()
        for d in self._docs.documents():
            (allowed if self._policy.allows(requester, d.acl) else denied).add(d.id)
        scope = Scope(requester, frozenset(allowed), frozenset(denied), self._auditor)
        scope.deny("document", denied)
        if requester is None:
            self._auditor.denied(None, "requester", [])
        return scope
