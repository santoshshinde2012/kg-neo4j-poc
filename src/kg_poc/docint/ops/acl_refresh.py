"""``docs acl-refresh``: read the source's access rules again and update the stored ones, without re-reading text.

A change in the source's rights (a group added or removed) reaches every question at once, because every
question builds its scope from the stored rules.

Every change is written to the audit trail (``acl_change``, with the rules before and after). Rules that name a group
no identity-provider group grants are reported, since nobody could ever be given that access by signing in.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kg_poc.docint.acl import AclReader
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.ops.audit import Auditor
from kg_poc.docint.ops.principals import Resolves, unresolved_groups, warning_lines
from kg_poc.docint.ports import DocReader, DocWriter


@dataclass(frozen=True, slots=True)
class AclChange:
    """The access rules of one stored document, before and after."""

    doc_id: str
    before: tuple[str, ...]
    after: tuple[str, ...]

    @property
    def added(self) -> tuple[str, ...]:
        """Rules the source has now and the store did not."""
        return tuple(r for r in self.after if r not in self.before)

    @property
    def removed(self) -> tuple[str, ...]:
        """Rules the store had and the source no longer has."""
        return tuple(r for r in self.before if r not in self.after)


@dataclass(frozen=True, slots=True)
class AclRefresh:
    """What one refresh found."""

    changes: tuple[AclChange, ...]
    unchanged: int
    not_in_source: tuple[str, ...]  # stored documents the folder no longer has (left as they are)
    unresolved: tuple[str, ...]  # group rules no identity-provider group grants
    applied: bool

    @property
    def in_sync(self) -> bool:
        """Whether every stored document's rules already match the source (no drift)."""
        return not self.changes


class AclRefresher:
    """Compares the stored access rules with the source and applies the differences."""

    def __init__(
        self,
        docs: DocReader,
        writer: DocWriter,
        reader: AclReader,
        auditor: Auditor,
        resolves: Resolves | None = None,
    ) -> None:
        """Create the refresher. ``resolves`` says whether a source group name is granted by some sign-in group."""
        self._docs = docs
        self._writer = writer
        self._reader = reader
        self._auditor = auditor
        self._resolves = resolves

    def refresh(self, folder: Path, *, dry_run: bool = False, actor: str = "operator") -> AclRefresh:
        """Read the folder's rules for every stored document and apply what changed (nothing with ``dry_run``)."""
        source = {f"{e.key}@{e.version}": e for e in entries_from_folder(folder)}
        changes: list[AclChange] = []
        missing: list[str] = []
        unchanged = 0
        acls: list[tuple[str, ...]] = []
        for doc in self._docs.documents():
            entry = source.get(doc.id)
            if entry is None:
                missing.append(doc.id)
                continue
            after = tuple(self._reader.read(entry))
            acls.append(after)
            if after == doc.acl:
                unchanged += 1
                continue
            change = AclChange(doc.id, doc.acl, after)
            changes.append(change)
            if not dry_run:
                self._writer.set_acl(doc.id, after)
                self._auditor.log(
                    "acl_change",
                    doc.id,
                    actor=actor,
                    before=list(change.before),
                    after=list(change.after),
                    added=list(change.added),
                    removed=list(change.removed),
                )
        unresolved = unresolved_groups(acls, self._resolves)
        return AclRefresh(tuple(changes), unchanged, tuple(missing), unresolved, applied=not dry_run)


def check_line(result: AclRefresh, folder: Path) -> str:
    """The one-line outcome of ``docs acl-refresh --check``: in sync, or how many documents drifted and what to run."""
    if result.in_sync:
        return "in sync: the stored access rules match the source"
    count = len(result.changes)
    return f"drift: {count} stored document(s) differ from the source; run ./run.sh docs acl-refresh {folder}"


def render(result: AclRefresh) -> str:
    """The refresh as readable lines."""
    lines: list[str] = []
    verb = "updated" if result.applied else "would update"
    for c in result.changes:
        lines.append(f"{verb} {c.doc_id}: {', '.join(c.before) or '(none)'} -> {', '.join(c.after) or '(none)'}")
        if c.added:
            lines.append(f"  added:   {', '.join(c.added)}")
        if c.removed:
            lines.append(f"  removed: {', '.join(c.removed)}")
    lines.append(f"{len(result.changes)} changed, {result.unchanged} unchanged")
    if result.not_in_source:
        lines.append(f"not in the source folder (left as they are): {', '.join(result.not_in_source)}")
    lines.extend(warning_lines(result.unresolved))
    return "\n".join(lines)
