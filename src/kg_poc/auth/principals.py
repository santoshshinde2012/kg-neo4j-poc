"""From the identity provider's group paths to the group names the source documents use, exactly.

A Keycloak group is named by its full path (``/finance/ap``). By default a path maps to the same name without the
leading slash (``/procurement`` is ``group:procurement``, ``/finance/ap`` is ``group:finance/ap``). A map file can
name the path for a source group instead (``{"groups": {"finance-ap": "/finance/ap"}}``); then only the paths it
names count, and any other path is ignored and reported.

There is no inheritance: a member of ``/finance/ap`` is not a member of ``/finance``. A parent group grants its
children only when the source lists them, or when the map file maps the same source name to each path.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Mapped:
    """The source group names a set of paths maps to, and the paths that map to nothing."""

    groups: frozenset[str]
    unmapped: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class PrincipalMap:
    """Exact mapping between identity-provider group paths and source group names."""

    by_path: Mapping[str, frozenset[str]] = field(default_factory=dict)  # path -> source group names
    explicit: bool = False  # True when a map file says which paths count

    @staticmethod
    def by_group_path() -> PrincipalMap:
        """The default: a path maps to itself without the leading slash."""
        return PrincipalMap()

    @staticmethod
    def from_groups(groups: Mapping[str, str | list[str]]) -> PrincipalMap:
        """A map from source group name to one path (or a list of paths)."""
        by_path: dict[str, set[str]] = {}
        for name, paths in groups.items():
            for path in [paths] if isinstance(paths, str) else paths:
                if not isinstance(path, str) or not path.startswith("/") or not name.strip():
                    raise ValueError(f"the map entry {name!r}: {path!r} is not a source group and a /group/path")
                by_path.setdefault(path.rstrip("/") or "/", set()).add(name.strip())
        return PrincipalMap({p: frozenset(n) for p, n in by_path.items()}, explicit=True)

    @staticmethod
    def load(path: Path) -> PrincipalMap:
        """Read a map file: ``{"groups": {"<source group>": "/keycloak/path" | ["/path", ...]}}``."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"the principal map {path} could not be read: {exc}") from exc
        groups = data.get("groups") if isinstance(data, dict) else None
        if not isinstance(groups, dict):
            raise ValueError(f"the principal map {path} needs a 'groups' object")
        return PrincipalMap.from_groups(groups)

    def map(self, paths: Iterable[str]) -> Mapped:
        """The source group names for these paths. Unmapped paths are left out and logged once each call."""
        groups: set[str] = set()
        unmapped: set[str] = set()
        for raw in paths:
            path = raw.rstrip("/") or raw
            if not self.explicit:
                name = path.lstrip("/")
                (groups.add(name) if name else unmapped.add(raw))
            elif path in self.by_path:
                groups.update(self.by_path[path])
            else:
                unmapped.add(raw)
        if unmapped:
            log.warning("group paths with no source group, ignored: %s", ", ".join(sorted(unmapped)))
        return Mapped(frozenset(groups), frozenset(unmapped))

    def paths_for(self, name: str) -> frozenset[str]:
        """The paths that grant a source group name (empty when none does)."""
        if not self.explicit:
            return frozenset({f"/{name}"})
        return frozenset(p for p, names in self.by_path.items() if name in names)
