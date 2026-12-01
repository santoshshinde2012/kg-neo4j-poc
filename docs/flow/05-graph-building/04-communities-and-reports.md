# Graph building: Communities and reports

Step 4 of 4 in [Graph building](../05-graph-building.md), part 5 of 7 in the [document flow](../README.md). Previous: [Graph building: Entity resolution](03-entity-resolution.md). Next: [Knowledge stores: Knowledge graph](../06-knowledge-stores/01-knowledge-graph.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-graph-building-communities-and-reports-dark.svg">
    <img src="../../images/step-graph-building-communities-and-reports-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Graph building stage, step 4 of 4: Communities and reports." width="760">
  </picture>
</p>

Entities that link to each other are grouped (Leiden, in Neo4j Graph Data Science) and each group gets a short report. Whole-collection questions are answered from these reports.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the thread's two files

The relations that join the entities:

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

## Command

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/relations.cypher
./run.sh docs graph communities --full
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/communities.cypher
```

## Output

The communities and their reports:

<!-- output: s5-communities-out -->
```text
communities: 1 built, 6 entities grouped
  C001    6 entities  Acme Supply Agreement / Acme Corp  [ACME-SUPPLY@2]
       6 linked entities across 1 document(s) (Acme Supply Agreement). Main entities: Acme Supply Agreement (Contract), Acme Corp (Organization). Links: 5 HAS_CLAUSE, 1 PARTY_TO. Evidence: This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). Evidence: The Supplier delivers the products below at these unit prices.
```

As stored in Neo4j:

<!-- output: s5-communities-cypher -->
```text
community, title, entities
"C001", "Acme Supply Agreement / Acme Corp", 6
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-communities-dark.png">
    <img src="../../images/flow/flow-communities-light.png" alt="Neo4j Browser graph. Purple entity nodes point with IN_COMMUNITY to a red community node." width="760">
  </picture>
</p>

Each community node with the entities that belong to it. Query `examples/flow/queries/view-communities.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-communities.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-communities.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-communities -->
```text
Nodes drawn: 7
  Entity          6
  Community       1
Relationships drawn: 6
  IN_COMMUNITY    6
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- One community of six entities forms around the contract; the report names the main entities and counts the links.
- A question like `Summarize the main themes across all documents` is answered from this report, not from a few chunks.

## Limits

- Only one community forms on two documents; a larger corpus gives more.
- Leiden runs in Neo4j Graph Data Science (the Community edition bundled in the image). Without a database, the memory backend uses the plain-Python Louvain method.

## Proof

- Code: `src/kg_poc/docint/graph/communities/service.py`, `src/kg_poc/adapters/neo4j_leiden.py`, `src/kg_poc/docint/graph/communities/detect.py`
- Test: `tests/unit/test_docint_communities.py`

Back to the stage guide: [Graph building](../05-graph-building.md). All steps: [the document flow](../README.md).
