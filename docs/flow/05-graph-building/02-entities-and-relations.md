# Graph building: Entities and relations

Step 2 of 4 in [Graph building](../05-graph-building.md), part 5 of 7 in the [document flow](../README.md). Previous: [Graph building: Ontology](01-ontology.md). Next: [Graph building: Entity resolution](03-entity-resolution.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-graph-building-entities-and-relations-dark.svg">
    <img src="../../images/step-graph-building-entities-and-relations-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Graph building stage, step 2 of 4: Entities and relations." width="760">
  </picture>
</p>

The extractor finds mentions in each chunk, the checker removes anything the ontology does not allow, and each fact keeps the sentence and chunk that support it. The default extractor is rule-based; an Ollama model can be set.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the thread's two files

`docs graph build` reads the stored chunks and builds the graph:

<!-- output: s5-build -->
```text
graph run graph-1c23a0568e (extractor rules, cache hits 0)
entities: Amount 1, Clause 5, Contract 1, Location 1, Obligation 1, Organization 4, Product 5
mentions 31, facts 12, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: ABC Limited = ABC Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:abc-limited>organization:abc-ltd]
left out by the checker: 0
  unresolved reference: ACME-SUPPLY@2: 'Annex A' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Policy 4.2' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Annex B' points at nothing in the corpus
integrity: ok (4 rules)
communities: 1 built, 6 entities grouped
```

## Command

```bash
./run.sh docs graph build
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/entities.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/relations.cypher
./run.sh docs graph show --name Orion
```

## Output

The entities that remain after resolution:

<!-- output: s5-entities-out -->
```text
type, name, mentions
"Amount", "USD 10,000", 1
"Clause", "Acme Supply Agreement: Approval and vendor list", 1
"Clause", "Acme Supply Agreement: Delivery", 1
"Clause", "Acme Supply Agreement: Notice period", 1
"Clause", "Acme Supply Agreement: Parties", 1
"Clause", "Acme Supply Agreement: Products and price", 2
"Contract", "Acme Supply Agreement", 6
"Location", "EU", 1
"Obligation", "90 days written notice", 1
"Organization", "ABC Ltd", 3
"Organization", "Acme Corp", 1
"Organization", "Globex", 2
"Organization", "Orion", 3
"Product", "Sensor-Y", 2
"Product", "Widget-X", 2
"Product", "bearings", 1
"Product", "seals", 1
"Product", "sensors", 1
```

The relations between them:

<!-- output: s5-relations-out -->
```text
relation, source, target
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Approval and vendor list"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Delivery"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Notice period"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Parties"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Products and price"
"HAS_CLAUSE", "Acme Supply Agreement", "Acme Supply Agreement: Products and price"
"HAS_OBLIGATION", "Acme Supply Agreement: Notice period", "90 days written notice"
"PARTY_TO", "ABC Limited", "Acme Supply Agreement"
"PARTY_TO", "Acme Corp", "Acme Supply Agreement"
"SUPPLIES", "ABC Ltd", "bearings"
"SUPPLIES", "Globex", "seals"
"SUPPLIES", "Orion", "sensors"
```

One entity with its mentions, confidence and the fact that supports it:

<!-- output: t5-orion-out -->
```text
Orion  [Organization]  organization:orion
  3 mentions, confidence 0.85
  -[SUPPLIES]-> sensors  (0.60, c002 of VENDOR-RISK-REVIEW@1)  "- Orion supplies sensors"
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-entity-graph-dark.png">
    <img src="../../images/flow/flow-entity-graph-light.png" alt="Neo4j Browser graph of purple entity nodes joined by arrows named after the relation, such as PARTY_TO, SUPPLIES and HAS_OBLIGATION." width="760">
  </picture>
</p>

The facts between entities: who is party to what, what supplies what, what carries which clause or obligation. Query `examples/flow/queries/view-entity-graph.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-entity-graph.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-entity-graph.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-entity-graph -->
```text
Nodes drawn: 15
  Entity           15
Relationships drawn: 13
  HAS_CLAUSE        6
  SUPPLIES          3
  PARTY_TO          2
  HAS_OBLIGATION    1
  SAME_AS           1
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- Each relation shows its confidence, the chunk and the exact sentence it came from, so a person can check it.
- Orion is found by the vendor vocabulary and by the line `Orion supplies sensors`, in three mentions.
- `unresolved reference` lines are honest: `Annex A` and `Policy 4.2` are named but not in the corpus.

## Limits

- The rule-based extractor is narrow. A vendor in neither the vocabulary nor a `<Name> supplies <goods>` line is missed.
- A model-based extractor would find more; it is tested with a fake post only.

## Proof

- Code: `src/kg_poc/docint/graph/extractors/rules.py`, `src/kg_poc/docint/graph/service.py`
- Test: `tests/unit/test_docint_graph.py`

Back to the stage guide: [Graph building](../05-graph-building.md). All steps: [the document flow](../README.md).
