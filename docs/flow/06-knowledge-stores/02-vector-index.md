# Knowledge stores: Vector index

Step 2 of 4 in [Knowledge stores](../06-knowledge-stores.md), part 6 of 7 in the [document flow](../README.md). Previous: [Knowledge stores: Knowledge graph](01-knowledge-graph.md). Next: [Knowledge stores: Provenance and versions](03-provenance-and-versions.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-knowledge-stores-vector-index-dark.svg">
    <img src="../../images/step-knowledge-stores-vector-index-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Knowledge stores stage, step 2 of 4: Vector index." width="760">
  </picture>
</p>

Each chunk is turned into a vector and stored with the name of the model that made it, in a Neo4j vector index. The embedder is `all-MiniLM-L6-v2` with the local models (`./run.sh models`); these captures use the offline fallback, a hashing embedder that matches words, not meaning. An Ollama embedding model can be set.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/acme-supply-agreement-v2.md`: the notice-period clause is chunk c004

`docs index` embeds every chunk:

<!-- output: s6-index -->
```text
embedded 13 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

## Command

```bash
./run.sh docs index
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/indexes.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/vector-index.cypher
./run.sh docs search 'notice period' --mode vector --limit 3
./run.sh docs search 'terminate the agreement' --mode vector --limit 3
```

## Output

The vector and full-text indexes in Neo4j:

<!-- output: s6-indexes-out -->
```text
name, type, on, state
"chunk_text", "FULLTEXT", ["Chunk"], "ONLINE"
"chunk_vec", "VECTOR", ["Chunk"], "ONLINE"
"entity_names", "FULLTEXT", ["Entity"], "ONLINE"
```

What is stored on a chunk:

<!-- output: s6-vector-cypher -->
```text
chunk, model, dimensions, first_values
"ACME-SUPPLY@2:c003", "hashing-256", 256, [0.0, -0.126, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
```

A vector search for `notice period`:

<!-- output: s6-vector-search -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'notice period' (vector)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 3. Notice period (page 1)>  score 0.6624
   Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A.
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 0.5658
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
3. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 0.5000
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
```

A search that uses other words, `terminate the agreement`; the notice clause is not in the top three:

<!-- output: t6-vector-miss -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'terminate the agreement' (vector)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 0.6238
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 0.5987
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
3. VENDOR-RISK-REVIEW@1 p.1  <Vendor Risk Review > Vendor risk review (page 1)>  score 0.5778
   This review covers the three vendors under the supply agreement. Spend is in USD millions.
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-vector-dark.png">
    <img src="../../images/flow/flow-vector-light.png" alt="Neo4j Browser graph. Four yellow chunk nodes hang from gray section nodes and blue document nodes." width="760">
  </picture>
</p>

The four chunks the vector index finds nearest to one chunk, each on the section and document it belongs to. Query `examples/flow/queries/view-vector.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-vector.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-vector.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-vector -->
```text
Nodes drawn: 8
  Chunk           4
  Section         3
  Document        1
Relationships drawn: 7
  HAS_CHUNK       4
  HAS_SECTION     3
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- The vector store keeps the model name `hashing-256` with each vector, so vectors from different models are never mixed.
- For `notice period` the answer is near the top. For `terminate the agreement` it is not: the clause says `end this agreement`.
- Scores are close together (0.62, 0.60, 0.58): a hashing embedder separates poorly, which is why search is hybrid.

## Limits

- The hashing embedder of these captures shares words, not meaning. It is the offline fallback; `./run.sh models` adds a local embedding model.
- Changing the embedder means re-running `docs index`; the stored model name makes a mismatch visible.

## Proof

- Code: `src/kg_poc/docint/search/embedding.py`, `src/kg_poc/docint/search/indexing.py`
- Test: `tests/unit/test_docint_search.py`

Back to the stage guide: [Knowledge stores](../06-knowledge-stores.md). All steps: [the document flow](../README.md).
