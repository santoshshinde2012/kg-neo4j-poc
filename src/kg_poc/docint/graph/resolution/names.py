"""Cleaning and comparing names."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_SUFFIX = {
    "ltd": "ltd",
    "limited": "ltd",
    "inc": "inc",
    "incorporated": "inc",
    "corp": "corp",
    "corporation": "corp",
    "co": "co",
    "company": "co",
    "gmbh": "gmbh",
    "llc": "llc",
    "plc": "plc",
    "ag": "ag",
}


def clean_name(name: str) -> str:
    """Layer 1 cleaning: case, accents, punctuation and spacing only. 'A.B.C. Ltd' and 'ABC  Ltd' match."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"(?<=\b\w)\.(?=\w\b|\w\.|\s|$)", "", text)  # A.B.C. -> abc
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = text.split()
    if len(tokens) > 1 and all(len(t) == 1 for t in tokens[:-1]) and tokens[-1] in _SUFFIX:
        tokens = ["".join(tokens[:-1]), tokens[-1]]
    return " ".join(tokens)


def split_suffix(clean: str) -> tuple[str, str]:
    """The name without its legal suffix, and the suffix family ('ltd', 'inc', ...) or an empty string."""
    tokens = clean.split()
    if tokens and tokens[-1] in _SUFFIX:
        return " ".join(tokens[:-1]), _SUFFIX[tokens[-1]]
    return clean, ""


def similarity(a: str, b: str) -> float:
    """Likeness of two cleaned names from 0 to 1: the better of character likeness and word overlap."""
    if not a or not b:
        return 0.0
    ta, tb = set(a.split()), set(b.split())
    jaccard = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
    return round(max(SequenceMatcher(None, a, b).ratio(), jaccard), 3)
