"""General knowledge, labeled as such. Off by default: with nothing configured, no answer stays no answer."""

from __future__ import annotations


class NoGeneral:
    """General knowledge source that is switched off and never answers."""

    def answer(self, question: str) -> str | None:  # noqa: ARG002
        """Answer from general knowledge, or return None when this source is off."""
        return None
