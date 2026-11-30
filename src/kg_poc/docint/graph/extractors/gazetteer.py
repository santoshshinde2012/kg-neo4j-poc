"""A plain list of names the organization already knows.

Names the organization already knows (vendors, projects, products) as a plain list, so the rule extractor can
recognize a vendor written without a legal suffix, such as "Globex". The list is data, not code: it is a JSON file
of label to names, kept by the people who own the vendor master data.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

Span = tuple[int, int]
Match = tuple[str, str, Span]  # name, label, where it sits in the sentence


@dataclass(frozen=True, slots=True)
class Gazetteer:
    """Known names by label.

    A name is matched as a whole word, never as part of "Project Orion" or "Orion site", where it names something
    else.
    """

    entries: tuple[tuple[str, str], ...] = ()

    @staticmethod
    def of(names: Mapping[str, Sequence[str]]) -> Gazetteer:
        """Build a gazetteer from a list of known names."""
        return Gazetteer(tuple((name, label) for label, items in names.items() for name in items))

    def matches(self, sentence: str) -> list[Match]:
        """Return the known names found in the sentence."""
        found: list[Match] = []
        for name, label in sorted(self.entries, key=lambda e: -len(e[0])):
            pattern = rf"(?<![\w-])(?<!Project ){re.escape(name)}(?![\w-])(?! site)"
            found += [(name, label, m.span()) for m in re.finditer(pattern, sentence)]
        return found


def load_gazetteer(path: Path) -> Gazetteer:
    """The names in a vocabulary file; no file means no names (the extractor still works)."""
    if not path.is_file():
        return Gazetteer()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Gazetteer.of({str(label): [str(n) for n in names] for label, names in raw.items() if label != "about"})
