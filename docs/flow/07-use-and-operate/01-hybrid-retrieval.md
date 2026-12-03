# Use and operate: Hybrid retrieval

Step 1 of 4 in [Use and operate](../07-use-and-operate.md), part 7 of 7 in the [document flow](../README.md). Previous: [Knowledge stores: Keyword index](../06-knowledge-stores/04-keyword-index.md). Next: [Use and operate: LLM answers with citations](02-llm-answers-with-citations.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-use-and-operate-hybrid-retrieval-dark.svg">
    <img src="../../images/step-use-and-operate-hybrid-retrieval-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Use and operate stage, step 1 of 4: Hybrid retrieval." width="760">
  </picture>
</p>

Keyword and vector results are combined by reciprocal rank fusion, and the best are re-ranked. Each result carries its where-am-I line and score, and says which index found it.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the stores built in the earlier stages

## Command

```bash
./run.sh docs search 'notice period' --mode hybrid --limit 3
./run.sh docs search 'Widget-X price' --mode hybrid --limit 3
```

## Output

The top three chunks for `notice period`:

<!-- output: s7-hybrid-out -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'notice period' (hybrid)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 3. Notice period (page 1)>  score 0.0328
   found by: vector #1, keyword #1
   Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A.
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 0.0323
   found by: vector #2, keyword #2
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
3. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 0.0159
   found by: vector #3
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
```

The top three for `Widget-X price`; each shows which indexes found it and at which rank:

<!-- output: t7-hybrid-widget -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'Widget-X price' (hybrid)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 2. Products and price (page 1)>  score 0.0328
   found by: vector #1, keyword #1
   Table with 2 rows. Columns: Product, Unit price (USD), Minimum order. Widget-X | 13.50 | 500 Sensor-Y | 38.00 | 100
2. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 0.0323
   found by: vector #2, keyword #2
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
3. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 2. Products and price (page 1)>  score 0.0317
   found by: vector #3, keyword #3
   The Supplier delivers the products below at these unit prices. Prices are in US dollars and are fixed for the term.
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-hybrid-dark.png">
    <img src="../../images/flow/flow-hybrid-light.png" alt="Neo4j Browser graph. Yellow chunk nodes found by the keyword index and by the vector index, each on its gray section node and blue document node." width="760">
  </picture>
</p>

The best keyword hits with the five chunks nearest to the top one by vector, each on its section and document. Query `examples/flow/queries/view-hybrid.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-hybrid.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-hybrid.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-hybrid -->
```text
Nodes drawn: 12
  Chunk           5
  Section         5
  Document        2
Relationships drawn: 10
  HAS_CHUNK       5
  HAS_SECTION     5
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- `found by: vector #1, keyword #1` means both indexes agreed, which is the strongest evidence.
- Fusion uses ranks, not raw scores, so a hashing score of 0.6 and a keyword score of 1.6 can be combined fairly.

## Limits

- These captures use the word-overlap re-ranker, the offline fallback; after `./run.sh models` a cross-encoder re-ranks instead.

## Proof

- Code: `src/kg_poc/docint/search/service.py`, `src/kg_poc/docint/search/retrievers.py`
- Test: `tests/unit/test_docint_search.py`

Back to the stage guide: [Use and operate](../07-use-and-operate.md). All steps: [the document flow](../README.md).
