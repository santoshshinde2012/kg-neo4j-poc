# Knowledge stores: Keyword index

Step 4 of 4 in [Knowledge stores](../06-knowledge-stores.md), part 6 of 7 in the [document flow](../README.md). Previous: [Knowledge stores: Provenance and versions](03-provenance-and-versions.md). Next: [Use and operate: Hybrid retrieval](../07-use-and-operate/01-hybrid-retrieval.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-knowledge-stores-keyword-index-dark.svg">
    <img src="../../images/step-knowledge-stores-keyword-index-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Knowledge stores stage, step 4 of 4: Keyword index." width="760">
  </picture>
</p>

A full-text index finds the exact word, which is what a clause number or a product code needs and a vector search can miss.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/acme-supply-agreement-v2.md`: the words `notice` and `Widget-X` are in the contract

## Command

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/keyword.cypher
./run.sh docs search 'notice period' --mode keyword --limit 3
./run.sh docs search Widget-X --mode keyword --limit 3
```

## Output

The index queried directly for `notice`:

<!-- output: s6-keyword-cypher -->
```text
chunk, score, text
"ACME-SUPPLY@2:c004", 2.05, "Either party may end this agreement with 90 days written notice. Notic"
"VENDOR-RISK-REVIEW@1:c007", 1.04, "ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 da"
```

The same through the CLI:

<!-- output: s6-keyword-search -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
2 result(s) for 'notice period' (keyword)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 3. Notice period (page 1)>  score 3.1546
   Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A.
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 1.0428
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
```

A product code, `Widget-X`, found by its exact characters:

<!-- output: t6-keyword-code -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
2 result(s) for 'Widget-X' (keyword)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 2. Products and price (page 1)>  score 1.6180
   Table with 2 rows. Columns: Product, Unit price (USD), Minimum order. Widget-X | 13.50 | 500 Sensor-Y | 38.00 | 100
2. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 1.1311
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-keyword-dark.png">
    <img src="../../images/flow/flow-keyword-light.png" alt="Neo4j Browser graph. Yellow chunk nodes hang from gray section nodes and blue document nodes." width="760">
  </picture>
</p>

The chunks the keyword index ranks highest for notice (at most three), with their sections and documents. Query `examples/flow/queries/view-keyword.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-keyword.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-keyword.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-keyword -->
```text
Nodes drawn: 6
  Chunk           2
  Document        2
  Section         2
Relationships drawn: 4
  HAS_CHUNK       2
  HAS_SECTION     2
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- The price table's summary chunk ranks first for `Widget-X` because it holds the exact code.
- The keyword index and the vector index are both on the `Chunk` node, so hybrid retrieval queries one database.

## Limits

- A word the text spells differently (a plural, a synonym) is not found by the keyword index alone.

## Proof

- Code: `src/kg_poc/docint/search/retrievers.py`, `src/kg_poc/docint/search/memory_index.py`
- Test: `tests/unit/test_docint_search.py`

Back to the stage guide: [Knowledge stores](../06-knowledge-stores.md). All steps: [the document flow](../README.md).
