"""Rule-based question router (the hybrid design article, step 1).

A model-backed router can implement QuestionRouter instead.
"""

from __future__ import annotations

import re

from kg_poc.domain.questions import Intent, RoutedQuestion

_WHICH = re.compile(
    r"^\s*which\s+appliances?\s+(?:can|could)\s+cook\s+(?P<food>.+?)\s+(?:in|on|using)\s+(?:the\s+)?"
    r"(?P<mode>.+?)(?:\s+mode)?(?P<temperature>,?\s+and\s+at\s+what\s+(?:temperature|setting))?\s*\??\s*$",
    re.IGNORECASE,
)
_WHAT = re.compile(
    r"^\s*what\s+does\s+the\s+(?P<appliance>.+?)\s+(?:user\s+)?manual\s+say\s+about\s+(?P<topic>.+?)\s*\??\s*$",
    re.IGNORECASE,
)


class PatternRouter:
    """Classifies a question with patterns and pulls out the names and options in it."""

    def route(self, text: str) -> RoutedQuestion:
        """Classify the question and pull out the names and options in it."""
        if m := _WHICH.match(text):
            return RoutedQuestion(
                text=text,
                intent=Intent.WHICH_APPLIANCES,
                food=m.group("food").strip(),
                mode=m.group("mode").strip(),
                wants_temperature=m.group("temperature") is not None,
            )
        if m := _WHAT.match(text):
            return RoutedQuestion(
                text=text,
                intent=Intent.WHAT_DOES_IT_SAY,
                appliance=m.group("appliance").strip(),
                topic=m.group("topic").strip(),
            )
        return RoutedQuestion(text=text, intent=Intent.UNSUPPORTED)
