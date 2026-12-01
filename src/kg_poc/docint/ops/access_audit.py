"""Records what access control withheld. Ids only: the trail never holds the text of what was denied."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.docint.access import Requester
from kg_poc.docint.ops.audit import Auditor

ANONYMOUS = "anonymous"
MAX_IDS = 50  # a long list is cut, and the count says how many there were


class AuditingAccess:
    """Writes one ``access_denied`` event per kind of item withheld, with the requester and the ids."""

    def __init__(self, auditor: Auditor) -> None:
        """Create the access auditor."""
        self._auditor = auditor

    def denied(self, requester: Requester | None, kind: str, ids: Sequence[str]) -> None:
        """Record that these items were withheld from the requester."""
        who = requester.user if requester and requester.user else ANONYMOUS
        self._auditor.log(
            "access_denied",
            kind,
            actor=who,
            groups=sorted(requester.groups) if requester else [],
            caller=requester.caller if requester else "",
            basis=requester.basis if requester else "",
            membership=requester.membership if requester else "",
            count=len(ids),
            ids=list(ids[:MAX_IDS]),
            reason="no requester" if requester is None else "no matching access rule",
        )
