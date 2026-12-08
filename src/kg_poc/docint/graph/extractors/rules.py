"""A rule-based extractor for contracts, policies and vendor records.

It runs with no model and gives the same answer every time; a model-based extractor can be used instead through the
same interface. Each rule gives its own confidence: a company name with a legal suffix is near certain, an inferred
party role is not.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from kg_poc.docint.graph.extractors.gazetteer import Gazetteer
from kg_poc.docint.graph.model import ExtractedEntity as E
from kg_poc.docint.graph.model import ExtractedRelation as R
from kg_poc.docint.graph.model import ExtractionResult, IdPair
from kg_poc.docint.graph.ontology import ONTOLOGY, Ontology

_SUFFIX = r"(?:Ltd\.?|Limited|Inc\.?|Incorporated|Corp\.?|Corporation|GmbH|LLC|PLC)"
_ORG = re.compile(rf"(?<![\w.])((?:[A-Z][\w&.\-]*\s+){{0,3}}?[A-Z][\w&.\-]*?)\s+({_SUFFIX})(?!\w)")
_LEADING = {"The", "This", "Every", "Either", "Orders", "Late", "Price", "Prices", "Notice", "Contact", "Both", "Each"}
_TAX = re.compile(r"\b([A-Z]{2}[\dA-Z]{2,}-?[\dA-Z]{5,})\b")
_EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
_PRODUCT = re.compile(r"\b([A-Z][a-z]+-[A-Z0-9])\b")
_PROJECT = re.compile(r"\bProject ([A-Z][a-z]+)\b")
_AMOUNT = re.compile(r"\b((?:USD|EUR|GBP)\s?\d[\d,]*(?:\.\d+)?)")
_REGULATION = re.compile(r"\b(GDPR|SOX|ISO\s?\d{4,5})\b")
_REGION = re.compile(r"\bin the ([A-Z]{2,5}) region\b")
_SITE = re.compile(r"\b(?:at|for) the ([A-Z][a-z]+) site\b")
_PERSON = re.compile(r"\b(?:Contact|Signed by):?\s+([A-Z][a-z]+ [A-Z][a-z]+)\b")
_BETWEEN = re.compile(r"\bbetween ([^.]*?)(?: \(|,| and )")
_NOTICE = re.compile(r"\b(\d+) days? written notice\b")
_PAYMENT = re.compile(r"\bpays? [^.]*?within (\d+) days\b")
_SUPPLIES = re.compile(r"\bsupplies ([A-Z][a-z]+-[A-Z0-9])\b")
_PROVIDES = re.compile(r"\bThe Supplier (?:provides|delivers|supplies) ([A-Z][a-z]+-[A-Z0-9])\b")
_PRICE_MOVE = re.compile(r"\b([A-Z][a-z]+-[A-Z0-9]) from ((?:USD|EUR|GBP)\s?[\d,.]+) to ((?:USD|EUR|GBP)\s?[\d,.]+)")
_ROLES = {"Supplier", "Customer", "Vendor", "Buyer", "Party", "Seller", "Contractor"}
_CUE = re.compile(r"(?<![\w.])((?:[A-Z][\w&\-]*\s+){0,2}[A-Z][\w&\-]*)\s+supplies\s+([a-z]+)(?=\s|[.,;:)]|$)")
_NOUN_STOP = {"the", "a", "an", "all", "any", "to", "each", "both", "only", "no"}
_DEPARTMENTS = ("Procurement", "Legal", "Finance", "IT")
_SPLIT = re.compile(r"\n|(?<=[a-z0-9)])[.!?]\s+(?=[A-Z])")


def _sentences(text: str) -> list[str]:
    """Split the text into sentences."""
    return [s.strip() for s in _SPLIT.split(text) if s.strip()]


def _org_name(match: re.Match[str]) -> str:
    """Return the organization name in a match."""
    words = match.group(1).split()
    while len(words) > 1 and words[0] in _LEADING:
        words = words[1:]
    return f"{' '.join(words)} {match.group(2).rstrip('.')}"


def _orgs(sentence: str) -> list[str]:
    """Find the organization names in a sentence."""
    return [_org_name(m) for m in _ORG.finditer(sentence)]


def _ids_for(sentence: str) -> tuple[IdPair, ...]:
    """Find the identifiers in a sentence."""
    found: list[IdPair] = [("tax_id", m) for m in _TAX.findall(sentence) if any(ch.isdigit() for ch in m)]
    found += [("domain", d) for d in _EMAIL.findall(sentence)]
    return tuple(found)


@dataclass
class _Scan:
    """What is known about one chunk while its sentences are read."""

    title: str
    anchor: str = ""  # Contract or Policy when the chunk belongs to one
    parties: list[str] = field(default_factory=list)
    entities: list[E] = field(default_factory=list)
    relations: list[R] = field(default_factory=list)

    def clause(self) -> str:
        """Return the clause being scanned."""
        return next((e.name for e in self.entities if e.label == "Clause"), "")


class RuleExtractor:
    """Extracts entities and relations with fixed rules and a gazetteer, no model needed."""

    name = "rules"
    RULES_VERSION = "rules-4"

    def __init__(self, gazetteer: Gazetteer | None = None, ontology: Ontology = ONTOLOGY) -> None:
        """Create the rule extractor. An ontology with LOCATED_IN gets that relation for a site in a region."""
        self._gazetteer = gazetteer or Gazetteer()
        self._ontology = ontology
        self._located_in = ontology.relation("LOCATED_IN") is not None

    @property
    def prompt_version(self) -> str:
        """The rules version, plus the ontology version when it is not the first, so caches never mix the two."""
        if self._ontology.version == ONTOLOGY.version:
            return self.RULES_VERSION
        return f"{self.RULES_VERSION}+{self._ontology.version}"

    def extract(self, text: str, context: str) -> ExtractionResult:
        """Extract entities and relations from text."""
        parts = [p.strip() for p in context.split(">")]
        scan = _Scan(parts[0])
        section = re.sub(r"\s*\(page \d+\)$", "", parts[-1]) if len(parts) > 1 else ""
        self._anchor(scan, section, text)
        for sentence in _sentences(text):
            self._sentence(sentence, scan)
        if _is_risk_register(scan.title, section):
            for line in text.splitlines():
                if line.startswith("- "):
                    scan.entities.append(E(_risk_name(line[2:]), "Risk", 0.8, line[2:].strip()))
        return ExtractionResult(tuple(scan.entities), tuple(scan.relations))

    @staticmethod
    def _anchor(scan: _Scan, section: str, text: str) -> None:
        """The contract or policy this chunk belongs to, and its clause."""
        lowered = scan.title.lower()
        label = (
            "Contract" if ("contract" in lowered or "agreement" in lowered) else "Policy" if "policy" in lowered else ""
        )
        if not label:
            return
        scan.anchor = label
        first = _sentences(text)[0] if text.strip() else scan.title
        scan.entities.append(E(scan.title, label, 0.95, first))
        clause = re.sub(r"^[\d.]+\s*", "", section).strip()
        if clause and clause != scan.title:
            name = f"{scan.title}: {clause}"
            scan.entities.append(E(name, "Clause", 0.9, first))
            scan.relations.append(R(scan.title, label, "HAS_CLAUSE", name, "Clause", 0.9, first))

    def _sentence(self, s: str, scan: _Scan) -> None:
        """Apply every rule to one sentence."""
        orgs = _orgs(s)
        ids = _ids_for(s)
        for org in orgs:
            scan.entities.append(E(org, "Organization", 0.9, s, ids if len(orgs) == 1 else ()))
        known = self._known_names(s, orgs, scan)
        self._supplier_lines(s, known, scan)
        self._things(s, scan)
        self._places(s, scan)
        self._parties(s, orgs, scan)
        self._obligations(s, scan)

    def _known_names(self, s: str, orgs: list[str], scan: _Scan) -> set[str]:
        """Organizations written without a legal suffix: names from the vocabulary, then the cue "<Name> supplies"."""
        taken = [m.span() for m in _ORG.finditer(s)]
        names: set[str] = set(orgs)
        for name, label, (a, b) in self._gazetteer.matches(s):
            if not any(a < y and x < b for x, y in taken):
                scan.entities.append(E(name, label, 0.85, s))
                taken.append((a, b))
                names.add(name)
        return names

    @staticmethod
    def _supplier_lines(s: str, known: set[str], scan: _Scan) -> None:
        """Handle "<Name> supplies <goods>".

        The name is an organization (less sure when the vocabulary does not know it) and the goods are a product.
        """
        for m in _CUE.finditer(s):
            words = m.group(1).split()
            while len(words) > 1 and words[0] in _LEADING:
                words = words[1:]
            name, goods = " ".join(words), m.group(2)
            if words[0] in _LEADING | _ROLES or goods in _NOUN_STOP:
                continue
            if name not in known:
                scan.entities.append(E(name, "Organization", 0.7, s))
            scan.entities.append(E(goods, "Product", 0.6, s))
            scan.relations.append(R(name, "Organization", "SUPPLIES", goods, "Product", 0.6, s))

    @staticmethod
    def _things(s: str, scan: _Scan) -> None:
        """Find product and material names in a sentence."""
        out = scan.entities
        out += [E(m.group(1), "Person", 0.8, s) for m in _PERSON.finditer(s)]
        out += [E(m.group(1), "Product", 0.85, s) for m in _PRODUCT.finditer(s)]
        out += [E(f"Project {m.group(1)}", "Project", 0.9, s) for m in _PROJECT.finditer(s)]
        out += [E(re.sub(r"\s+", " ", m.group(1)), "Amount", 0.9, s) for m in _AMOUNT.finditer(s)]
        for m in _REGULATION.finditer(s):
            out.append(E(m.group(1), "Regulation", 0.9, s))
            if scan.anchor == "Contract":
                scan.relations.append(R(scan.title, "Contract", "GOVERNED_BY", m.group(1), "Regulation", 0.8, s))
        out += [E(d, "Department", 0.8, s) for d in _DEPARTMENTS if "|" in s and re.search(rf"\|\s*{d}\s*\|", s)]

    def _places(self, s: str, scan: _Scan) -> None:
        """Find places in a sentence."""
        region = _REGION.search(s)
        site = _SITE.search(s)
        if region:
            scan.entities.append(E(region.group(1), "Location", 0.8, s))
        if site:
            name = f"{site.group(1)} site"
            scan.entities.append(E(name, "Location", 0.7, s))
            if region and self._located_in:
                scan.relations.append(R(name, "Location", "LOCATED_IN", region.group(1), "Location", 0.7, s))
            elif region:
                scan.relations.append(
                    R(name, "Location", "RELATED_TO", region.group(1), "Location", 0.7, s, "located_in")
                )

    @staticmethod
    def _parties(s: str, orgs: list[str], scan: _Scan) -> None:
        """Find the parties to an agreement in a sentence."""
        if scan.anchor == "Contract" and len(orgs) >= 2 and _BETWEEN.search(s):
            scan.parties[:] = orgs[:2]  # the first is the buyer, the second the supplier
            scan.relations += [R(o, "Organization", "PARTY_TO", scan.title, "Contract", 0.9, s) for o in orgs[:2]]
        for m in _SUPPLIES.finditer(s):
            if orgs:
                scan.relations.append(R(orgs[0], "Organization", "SUPPLIES", m.group(1), "Product", 0.9, s))
        provides = _PROVIDES.search(s)
        if provides and len(scan.parties) >= 2:
            # the role is inferred from the order of the parties, so the confidence is lower
            scan.relations.append(R(scan.parties[1], "Organization", "SUPPLIES", provides.group(1), "Product", 0.65, s))
        move = _PRICE_MOVE.search(s)
        if move:
            scan.relations.append(R(move.group(1), "Product", "RELATED_TO", move.group(3), "Amount", 0.75, s, "costs"))

    @staticmethod
    def _obligations(s: str, scan: _Scan) -> None:
        """Find obligations and who owes them in a sentence."""
        found = []
        if m := _NOTICE.search(s):
            found.append((f"{m.group(1)} days written notice", 0.85))
        if m := _PAYMENT.search(s):
            found.append((f"payment within {m.group(1)} days", 0.85))
        clause = scan.clause()
        for name, confidence in found:
            scan.entities.append(E(name, "Obligation", confidence, s))
            if clause and scan.anchor:
                scan.relations.append(R(clause, "Clause", "HAS_OBLIGATION", name, "Obligation", confidence, s))


def _is_risk_register(title: str, section: str) -> bool:
    """A list is a list of risks when the section says so, or the document is a register.

    A vendor list inside a risk review is a list of vendors.
    """
    return "risk" in section.lower() or "register" in title.lower()


_VERBS = {"is", "are", "leave", "leaves", "comes", "carries", "moved", "reported"}


def _risk_name(line: str) -> str:
    """Return the risk name from a register line."""
    if ":" in line[:50]:
        return line.split(":", 1)[0].strip()
    words: list[str] = []
    for word in line.split():
        if word in _VERBS or word.startswith("("):
            break
        words.append(word)
    return " ".join(words[:5]).rstrip(".")
