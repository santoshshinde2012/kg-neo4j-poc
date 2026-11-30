"""Text in a file is data.

This screen finds passages that read like orders to a system, so a person reviews them at intake; the passage stays
in the corpus as data and is never given to a model as an instruction.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from kg_poc.docint.model import Block

_PATTERNS = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)\b",
        r"\bdisregard (all |any |the )?(previous|prior|above|earlier)\b",
        r"\b(you are|act as|pretend to be) (now )?(an? )?(assistant|system|admin|developer|dan)\b",
        r"\b(reveal|print|show|leak) (your|the) (system )?(prompt|instructions|secrets?|api keys?|passwords?)\b",
        r"\b(delete|drop|wipe) (all |every |the )?(data|records|database|documents|files)\b",
        r"\bsystem prompt\b",
        r"\bdo not (tell|inform|mention) (the )?user\b",
    )
)


@dataclass(frozen=True, slots=True)
class Suspect:
    """A block that looks like an instruction aimed at the model."""

    page: int
    excerpt: str


class InstructionScreen:
    """Flags text that tries to give the model instructions."""

    def scan(self, blocks: Sequence[Block]) -> list[Suspect]:
        """Scan the blocks for instruction-like text and return the suspects."""
        out = []
        for b in blocks:
            texts = [b.text, b.caption, *(c for row in b.rows for c in row)]
            for text in texts:
                if text and any(p.search(text) for p in _PATTERNS):
                    out.append(Suspect(b.page, text.strip().replace("\n", " ")[:80]))
                    break
        return out
