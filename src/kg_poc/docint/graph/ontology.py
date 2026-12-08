"""The ontology written first: 13 kinds of things and a short list of relations, each with a one-line description.

Each ontology has a version. Version 2 promotes the ``located_in`` kind of RELATED_TO to its own LOCATED_IN relation;
docs/ontology-migration.md shows how a live graph moves from one version to the next.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OntologyClass:
    """A class of thing the graph may hold, such as Vendor or Contract."""

    name: str
    description: str


@dataclass(frozen=True, slots=True)
class RelationType:
    """A relation the graph may hold, with the classes it may connect."""

    name: str
    description: str
    domain: tuple[str, ...]
    range: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Ontology:
    """The small set of classes and relations the graph allows."""

    classes: tuple[OntologyClass, ...]
    relations: tuple[RelationType, ...]
    related_kinds: tuple[str, ...]  # the allowed values of the type property on RELATED_TO
    version: str = "docint/1"  # stamped on every fact written under this ontology

    def has_class(self, name: str) -> bool:
        """Return whether the class is defined."""
        return any(c.name == name for c in self.classes)

    def relation(self, name: str) -> RelationType | None:
        """Return the relation type with this name, or None."""
        return next((r for r in self.relations if r.name == name), None)

    def allows(self, relation: str, source: str, target: str) -> bool:
        """Return whether the relation may connect these two classes."""
        rel = self.relation(relation)
        return rel is not None and source in rel.domain and target in rel.range

    def class_names(self) -> list[str]:
        """Return the names of all classes."""
        return [c.name for c in self.classes]

    def prompt(self) -> str:
        """The ontology as text for a model: only these classes and relations may be used."""
        lines = ["Classes:", *(f"- {c.name}: {c.description}" for c in self.classes), "Relations:"]
        lines += [f"- {r.name} ({'|'.join(r.domain)} -> {'|'.join(r.range)}): {r.description}" for r in self.relations]
        lines.append(f"RELATED_TO needs a type from: {', '.join(self.related_kinds)}")
        return "\n".join(lines)


_ANY = (
    "Organization",
    "Person",
    "Department",
    "Contract",
    "Clause",
    "Obligation",
    "Policy",
    "Regulation",
    "Product",
    "Project",
    "Location",
    "Amount",
    "Risk",
)

ONTOLOGY = Ontology(
    classes=(
        OntologyClass("Organization", "A company or institution, such as a vendor or the buyer"),
        OntologyClass("Person", "A named individual, such as a contact or a signatory"),
        OntologyClass("Department", "A team inside the buyer, such as Legal or Procurement"),
        OntologyClass("Contract", "A signed agreement between parties"),
        OntologyClass("Clause", "A numbered or titled part of a contract or policy"),
        OntologyClass("Obligation", "Something a party must do, with its time limit"),
        OntologyClass("Policy", "An internal rule set, such as the procurement policy"),
        OntologyClass("Regulation", "An external law or standard"),
        OntologyClass("Product", "A good or service that is supplied"),
        OntologyClass("Project", "A named piece of work that contracts serve"),
        OntologyClass("Location", "A place, site or region"),
        OntologyClass("Amount", "A sum of money with its currency"),
        OntologyClass("Risk", "Something that could go wrong, as listed in a risk register"),
    ),
    relations=(
        RelationType("PARTY_TO", "The organization signed the contract", ("Organization",), ("Contract",)),
        RelationType("SUPPLIES", "The organization supplies the product", ("Organization",), ("Product",)),
        RelationType("HAS_CLAUSE", "The contract or policy contains the clause", ("Contract", "Policy"), ("Clause",)),
        RelationType("HAS_OBLIGATION", "The clause imposes the obligation", ("Clause",), ("Obligation",)),
        RelationType(
            "GOVERNED_BY", "The contract follows the policy or regulation", ("Contract",), ("Policy", "Regulation")
        ),
        RelationType("RELATED_TO", "Any other link; its type property says which", _ANY, _ANY),
    ),
    related_kinds=("located_in", "owns", "part_of", "mitigates", "costs", "listed_in", "works_for", "refers_to"),
)

# Version 2: a place inside another place is a LOCATED_IN relation, not RELATED_TO {type: 'located_in'}.
LOCATED_IN = RelationType("LOCATED_IN", "The place is inside the other place", ("Location",), ("Location",))
ONTOLOGY_V2 = Ontology(
    classes=ONTOLOGY.classes,
    relations=(*ONTOLOGY.relations, LOCATED_IN),
    related_kinds=tuple(k for k in ONTOLOGY.related_kinds if k != "located_in"),
    version="docint/2",
)
ONTOLOGIES: dict[str, Ontology] = {o.version: o for o in (ONTOLOGY, ONTOLOGY_V2)}
