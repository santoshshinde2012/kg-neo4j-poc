"""Group rules in the source that no sign-in group grants.

Such a rule can never be met by a signed-in user, so the document stays closed to that group (deny by default). It is
reported at intake and at every rights refresh, so an operator can fix the principal map or the source.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from kg_poc.docint.access import GROUP_PREFIX, rules_in

Resolves = Callable[[str], bool]  # whether a source group name is granted by some sign-in group


def unresolved_groups(acls: Iterable[Iterable[str]], resolves: Resolves | None) -> tuple[str, ...]:
    """The ``group:`` rules across these access lists that no sign-in group grants (none when nothing is known)."""
    if resolves is None:
        return ()
    groups = {r[len(GROUP_PREFIX) :] for acl in acls for r in rules_in(acl) if r.startswith(GROUP_PREFIX)}
    return tuple(sorted(f"{GROUP_PREFIX}{g}" for g in groups if not resolves(g)))


def warning_lines(unresolved: Iterable[str]) -> list[str]:
    """One readable warning per unresolved rule."""
    return [f"warning: {rule} is granted by no sign-in group (check KG_PRINCIPAL_MAP)" for rule in unresolved]
