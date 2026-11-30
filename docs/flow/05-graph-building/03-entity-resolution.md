# Graph building: Entity resolution

Step 3 of 4 in [Graph building](../05-graph-building.md), part 5 of 7 in the [document flow](../README.md). Previous: [Graph building: Entities and relations](02-entities-and-relations.md). Next: [Graph building: Communities and reports](04-communities-and-reports.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-graph-building-entity-resolution-dark.svg">
    <img src="../../images/step-graph-building-entity-resolution-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Graph building stage, step 3 of 4: Entity resolution." width="760">
  </picture>
</p>

The same thing written two ways is merged in layers: exact ids, normalized names, then a judge for the rest, with a review queue for pairs it cannot decide. Nothing is deleted: a merge is a link that can be undone.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the contract says `ABC Limited` and the PDF says `ABC Ltd`

The entities after the build. The two names are one organization:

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

## Command

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/entities.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/same-as.cypher
./run.sh docs graph show --name 'ABC Limited'
```

## Output

The link, read from Neo4j: layer 4, confidence 1.0:

<!-- output: s5-sameas-out -->
```text
from_name, to_name, layer, confidence
"ABC Limited", "ABC Ltd", 4, 1.0
```

The merged entity with its alias and the fact it supports:

<!-- output: s5-resolution-out -->
```text
ABC Ltd  [Organization]  organization:abc-ltd
  also written as: ABC Limited
  3 mentions, confidence 0.90
  -[PARTY_TO]-> Acme Supply Agreement  (0.90, c001 of ACME-SUPPLY@2)  "This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the "
  -[SUPPLIES]-> bearings  (0.60, c002 of VENDOR-RISK-REVIEW@1)  "- ABC Ltd supplies bearings"
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-resolution-dark.png">
    <img src="../../images/flow/flow-resolution-light.png" alt="Neo4j Browser graph. Grey mention nodes in two documents point with RESOLVES_TO to two purple entity nodes for ABC Ltd and ABC Limited, which are joined by SAME_AS." width="760">
  </picture>
</p>

The mentions in both documents merged into one organization, with the SAME_AS link between its two names. Query `examples/flow/queries/view-resolution.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-resolution.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-resolution.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-resolution -->
```text
Nodes drawn: 13
  Chunk           3
  Mention         3
  Section         3
  Document        2
  Entity          2
Relationships drawn: 13
  HAS_CHUNK       3
  HAS_MENTION     3
  HAS_SECTION     3
  RESOLVES_TO     3
  SAME_AS         1
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- `SAME_AS` is a relationship with a layer and a reason, so a wrong merge can be found and undone with `docs graph undo`.
- Layer 4 means the judge found the names the same apart from the legal suffix.
- Mentions in both documents now point to one organization, which is what lets one answer use both files.

## Limits

- The judge is rule-based. A pair it cannot decide goes to a review queue; here the queue is empty.

## Proof

- Code: `src/kg_poc/docint/graph/resolution/layers.py`, `src/kg_poc/docint/graph/resolution/names.py`
- Test: `tests/unit/test_docint_graph.py`

Back to the stage guide: [Graph building](../05-graph-building.md). All steps: [the document flow](../README.md).
