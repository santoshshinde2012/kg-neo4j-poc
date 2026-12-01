"""Person names found by a small spaCy pipeline, masked like any other personal data."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from functools import cached_property
from typing import Protocol, cast

from kg_poc.docint.privacy.redaction import Span

NAME_LABELS = frozenset({"PERSON"})


class Entity(Protocol):
    """What the detector needs from one entity spaCy found."""

    label_: str
    start_char: int
    end_char: int
    text: str


class Document(Protocol):
    """What the detector needs from one analyzed text."""

    @property
    def ents(self) -> Iterable[Entity]:
        """The entities found in the text."""


Pipeline = Callable[[str], Document]


class SpacyNameDetector:
    """Finds person names with named-entity recognition.

    It runs after the pattern detectors, so an email address that contains a name is masked as an email and not twice.
    """

    kind = "name"

    def __init__(self, load: Callable[[], Pipeline]) -> None:
        """Create the name detector. The pipeline is loaded on first use, so commands that read no text start fast."""
        self._load = load

    @classmethod
    def from_package(cls, package: str) -> SpacyNameDetector:
        """Use an installed spaCy pipeline, keeping only the parts that find entities."""
        return cls(lambda: _load_pipeline(package))

    @cached_property
    def _pipeline(self) -> Pipeline:
        """The loaded pipeline."""
        return self._load()

    def find(self, text: str) -> list[Span]:
        """Return the person names in the text."""
        return [
            Span(e.start_char, e.end_char, "[name]")
            for e in self._pipeline(text).ents
            if e.label_ in NAME_LABELS and _looks_like_name(e.text, text[: e.start_char])
        ]


# The small model mistakes defined terms ("the Supplier"), company names and document parts ("Annex B") for people.
# Masking those would erase the words a question needs, so they are not names. A person's name takes no article.
_ARTICLE = re.compile(r"\b(?:the|a|an|this|that|these|those|our|your|its|their)\s+$", re.IGNORECASE)
_WORDS = """
supplier customer vendor buyer seller client party parties owner contractor licensee licensor employer employee
inc incorporated ltd limited corp corporation co company llc llp plc gmbh ag bv sa group holdings partners
annex appendix schedule exhibit attachment section clause article policy agreement contract master list addendum
"""
_NOT_NAME_WORDS = frozenset(_WORDS.split())


def _looks_like_name(entity: str, before: str) -> bool:
    """A name has letters, no digits, is not a company or a document part, and does not follow an article."""
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", entity)
    return (
        bool(words)
        and len(entity.strip()) > 1
        and not any(ch.isdigit() for ch in entity)
        and not any(w.lower() in _NOT_NAME_WORDS for w in words)
        and not _ARTICLE.search(before)
    )


def _load_pipeline(package: str) -> Pipeline:
    """Load the installed spaCy pipeline without the parts that do not find entities."""
    import spacy  # noqa: PLC0415 - heavy; only when names are detected

    keep_only_entities = ["parser", "lemmatizer", "tagger", "attribute_ruler", "senter"]
    return cast("Pipeline", spacy.load(package, exclude=keep_only_entities))
