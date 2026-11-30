"""Questions, the context that can change an answer, and routing intents."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Intent(StrEnum):
    """The intent values."""

    WHICH_APPLIANCES = "which_appliances"  # graph first: which appliances, foods, modes and manual versions connect
    WHAT_DOES_IT_SAY = "what_does_it_say"  # documents first: the passage, footnote and restriction
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class UseContext:
    """Context that can change the answer (region, accessory, cook time). Missing values are None, never guessed."""

    region: str | None = None
    accessory: str | None = None
    cook_time: str | None = None


@dataclass(frozen=True, slots=True)
class RoutedQuestion:
    """A question after routing: its intent, names and options."""

    text: str
    intent: Intent
    food: str | None = None
    mode: str | None = None
    appliance: str | None = None
    topic: str | None = None
    wants_temperature: bool = False
