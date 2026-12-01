# Knowledge stores: Knowledge graph

Step 1 of 4 in [Knowledge stores](../06-knowledge-stores.md), part 6 of 7 in the [document flow](../README.md). Previous: [Graph building: Communities and reports](../05-graph-building/04-communities-and-reports.md). Next: [Knowledge stores: Vector index](02-vector-index.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-knowledge-stores-knowledge-graph-dark.svg">
    <img src="../../images/step-knowledge-stores-knowledge-graph-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Knowledge stores stage, step 1 of 4: Knowledge graph." width="760">
  </picture>
</p>

Documents, sections, chunks, mentions, entities, facts and communities are nodes and relationships in one graph, so a question can walk from an answer to its page.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the thread's two files, ingested and built

The result of the graph build:

<!-- output: s5-build -->
```text
graph run graph-8adcf4896f (extractor rules, cache hits 0)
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
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/counts.cypher
```

## Output

Node counts by label, counted by Neo4j itself:

<!-- output: s6-counts-out -->
```text
label, nodes
"Chunk", 13
"Community", 1
"Document", 2
"Entity", 19
"Figure", 1
"Mention", 31
"Section", 9
"Table", 2
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-knowledge-graph-dark.png">
    <img src="../../images/flow/flow-knowledge-graph-light.png" alt="Neo4j Browser graph of everything stored. Blue document nodes, gray sections, yellow chunks, small gray mentions, purple entities and a red community node, joined by their relationships." width="760">
  </picture>
</p>

The whole stored graph at once: documents, sections, chunks, mentions, entities, facts and the community. Query `examples/flow/queries/view-knowledge-graph.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-knowledge-graph.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-knowledge-graph.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-knowledge-graph -->
```text
Nodes drawn: 75
  Mention        31
  Entity         19
  Chunk          13
  Section         9
  Document        2
  Community       1
Relationships drawn: 99
  HAS_MENTION    31
  RESOLVES_TO    31
  HAS_CHUNK      13
  HAS_SECTION     9
  HAS_CLAUSE      6
  IN_COMMUNITY    6
  PARTY_TO        2
  SAME_AS         1
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- The counts agree with the build output: 13 chunks, 2 documents, 31 mentions, 19 entity nodes.
- Everything is in one database, so one query can go from a community to an entity, a mention, a chunk and a page.

## Limits

- Neo4j Community has one database and no clustering; see [production readiness](../../production-readiness.md).

## Proof

- Code: `src/kg_poc/adapters/neo4j_entities.py`, `src/kg_poc/adapters/neo4j_docint.py`
- Test: `tests/integration/test_neo4j_adapters.py`

Back to the stage guide: [Knowledge stores](../06-knowledge-stores.md). All steps: [the document flow](../README.md).
