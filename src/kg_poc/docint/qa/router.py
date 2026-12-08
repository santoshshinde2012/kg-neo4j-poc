"""The router: a few readable rules, in order, each naming the path it chooses and why.

A rule is a pattern and a path; adding a path is adding a rule and a handler.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from kg_poc.docint.qa.model import Route


@dataclass(frozen=True, slots=True)
class RouteRule:
    """One pattern that sends a question down a path."""

    path: str
    pattern: re.Pattern[str]
    reason: str


def _rule(path: str, pattern: str, reason: str) -> RouteRule:
    """Build one routing rule."""
    return RouteRule(path, re.compile(pattern, re.IGNORECASE), reason)


DEFAULT_RULES: tuple[RouteRule, ...] = (
    _rule(
        "big_picture",
        r"\b(overview|big picture|main themes?|summar(y|ize|ise) (of )?(all|everything|the whole)|"
        r"across (all|the|our) (documents|contracts|vendors))\b",
        "a question about the whole collection, answered from community summaries",
    ),
    _rule(
        "counting",
        r"\b(how many (?!(days|weeks|months|years|hours|times)\b)|count|number of|list (all|the|every)|"
        r"which (contracts|vendors|documents|suppliers) .*(also|and) .*(mention|include|cover))\b",
        "counting, listing or filtering is a query, not a reading",
    ),
    _rule(
        "sheet",
        r"\b(unit price|price|prices|cost|total|sum|average|minimum order|maximum|quantity|how much)\b",
        "numbers in a table are read from the table itself",
    ),
    _rule(
        "sheet",
        r"\b(level|rating|score|status|grade|region|owner|spend|due|tax id|category)\b",
        "a value in a table is read from the table itself",
    ),
    _rule(
        "linked",
        r"\b(who|which) .*\b(suppl(y|ies|ier)|part(y|ies)|signed|governed|owns?|approved)\b|"
        r"\b(related to|located|connected|relationship|mentioned in|refers? to|as per)\b",
        "the answer needs links between things, so search is followed by a short graph walk",
    ),
)
DEFAULT_PATH = Route("simple_fact", "a single fact is found by search and re-rank")


class RuleRouter:
    """Chooses the answer path with fixed rules."""

    def __init__(self, rules: tuple[RouteRule, ...] = DEFAULT_RULES) -> None:
        """Create the rule router."""
        self._rules = rules

    def route(self, question: str) -> Route:
        """Choose the answer path for the question."""
        for rule in self._rules:
            if rule.pattern.search(question):
                return Route(rule.path, rule.reason)
        return DEFAULT_PATH


class FixedRouter:
    """Sends every question down one path: the plain-search baselines use it to switch the graph off."""

    def __init__(self, path: str, reason: str) -> None:
        """Create a router that always chooses ``path``."""
        self._route = Route(path, reason)

    def route(self, question: str) -> Route:  # noqa: ARG002 - the port's signature
        """Choose the fixed path."""
        return self._route
