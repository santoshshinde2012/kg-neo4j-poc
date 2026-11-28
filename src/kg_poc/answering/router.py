"""Rule-based question router (article 052, step 1). A model-backed router can implement QuestionRouter instead."""

from __future__ import annotations

import re

from kg_poc.domain.questions import Intent, RoutedQuestion

_WHICH = re.compile(
    r"^\s*which\s+products?\s+(?:are|is)\s+label(?:l)?ed\s+for\s+(?:use\s+on\s+)?(?P<crop>.+?)\s+against\s+"
    r"(?P<pest>.+?)(?P<rate>,?\s+and\s+at\s+what\s+rate)?\s*\??\s*$",
    re.IGNORECASE,
)
_WHAT = re.compile(
    r"^\s*what\s+does\s+the\s+(?P<product>.+?)\s+label\s+say\s+about\s+(?P<topic>.+?)\s*\??\s*$", re.IGNORECASE
)


class PatternRouter:
    def route(self, text: str) -> RoutedQuestion:
        if m := _WHICH.match(text):
            return RoutedQuestion(
                text=text,
                intent=Intent.WHICH_PRODUCTS,
                crop=m.group("crop").strip(),
                pest=m.group("pest").strip(),
                wants_rate=m.group("rate") is not None,
            )
        if m := _WHAT.match(text):
            return RoutedQuestion(
                text=text,
                intent=Intent.WHAT_DOES_IT_SAY,
                product=m.group("product").strip(),
                topic=m.group("topic").strip(),
            )
        return RoutedQuestion(text=text, intent=Intent.UNSUPPORTED)
