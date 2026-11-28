"""Questions, application context and routing intents."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Intent(StrEnum):
    WHICH_PRODUCTS = "which_products"  # graph first: which products, crops, pests and label versions connect
    WHAT_DOES_IT_SAY = "what_does_it_say"  # documents first: the passage, footnote and restriction
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class ApplicationContext:
    """Context that can change an application-specific answer. Missing values are None, never guessed."""

    market: str | None = None
    method: str | None = None
    timing: str | None = None


@dataclass(frozen=True, slots=True)
class RoutedQuestion:
    text: str
    intent: Intent
    crop: str | None = None
    pest: str | None = None
    product: str | None = None
    topic: str | None = None
    wants_rate: bool = False
