# Use and operate: LLM answers with citations

Step 2 of 4 in [Use and operate](../07-use-and-operate.md), part 7 of 7 in the [document flow](../README.md). Previous: [Use and operate: Hybrid retrieval](01-hybrid-retrieval.md). Next: [Use and operate: Business users](03-business-users.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-use-and-operate-llm-answers-with-citations-dark.svg">
    <img src="../../images/step-use-and-operate-llm-answers-with-citations-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Use and operate stage, step 2 of 4: LLM answers with citations." width="760">
  </picture>
</p>

A router picks a path (simple fact, table, linked, whole collection), evidence is gathered, and claims are written and checked against their evidence. Every claim cites its source chunk, and the answer carries one of four rungs.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: eight questions about the thread's two documents

## Command

```bash
./run.sh docs ask 'Which vendor carries the highest risk?'
./run.sh docs ask 'What is the unit price of Widget-X?'
./run.sh docs ask 'How many days notice for renewal in the addendum?'
./run.sh docs ask 'What is Orion'"'"'s risk level?'
./run.sh docs ask 'Which vendors carry high risk?'
./run.sh docs ask 'What are the unit price of Widget-X and the payment terms?'
./run.sh docs ask 'What is the penalty for late delivery?'
./run.sh docs ask 'Summarize the main themes across all documents'
```

## Output

ANSWER, from the PDF's text (page 1):

<!-- output: s7-ask-answer -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Orion carries the highest risk because it is a single source for sensors. [E1]

Sources:
  [E1] Vendor Risk Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.4, 0.6, 0.4))
```

ANSWER, from the contract's price table:

<!-- output: s7-ask-table -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (numbers in a table are read from the table itself)

Widget-X, Unit price (USD): 13.50 (table with columns Product, Unit price (USD), Minimum order) [E1]

Sources:
  [E1] Acme Supply Agreement 2, page 1 (valid from 2026-07-01)
```

ANSWER, from the scanned page that OCR read (page 3):

<!-- output: s7-ask-scan -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Renewal notice must be given 90 days before expiry. [E1]

Sources:
  [E1] Vendor Risk Review 1, page 3, 3. Spend by region (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2))
```

ANSWER, read from the risk table's Orion row:

<!-- output: s7-ask-orion -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (a value in a table is read from the table itself)

Orion, Risk: High (table with columns Vendor, Region, Spend, Risk) [E1]

Sources:
  [E1] Vendor Risk Review 1, page 1 (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

ANSWER WITH A WARNING: the table row is found, but only part of the question's words are in it:

<!-- output: s7-ask-warning -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER WITH A WARNING]  route: simple_fact (a single fact is found by search and re-rank)

Columns: Vendor, Region, Spend, Risk. [E3]
  ! the evidence is thin: only part of the question's words appear in it

Sources:
  [E3] Vendor Risk Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

PARTIAL ANSWER: the price is found, the payment terms are not in the documents:

<!-- output: s7-ask-partial -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[PARTIAL ANSWER]  route: sheet (numbers in a table are read from the table itself)

Widget-X, Unit price (USD): 13.50 (table with columns Product, Unit price (USD), Minimum order) [E1]
  ! no evidence was found for: the payment terms

Sources:
  [E1] Acme Supply Agreement 2, page 1 (valid from 2026-07-01)
```

COULD NOT ANSWER: the contract states no penalty, so the system says so and shows what it found nearby:

<!-- output: s7-ask-decline -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[COULD NOT ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

I could not find this. I looked in documents (rerank search).
  Why: the information is not in the documents

Related, not an answer:
  [E1] Acme Supply Agreement 2, page 2, 5. Delivery (valid from 2026-07-01): The Supplier delivers within 14 days of an order. Late delivery is reported to the Customer's buyer 
  [E2] Vendor Risk Review 1, page 3, 3. Spend by region (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2)): ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 days before expiry. Late notice 

Ask with other words, name the document, or send the file that holds the answer.
```

The whole-collection path, answered from the community report:

<!-- output: s7-ask-whole -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: big_picture (a question about the whole collection, answered from community summaries)

Acme Supply Agreement / Acme Corp: 6 linked entities across 1 document(s) (Acme Supply Agreement). Main entities: Acme Supply Agreement (Contract), Acme Corp (Organization). Links: 5 HAS_CLAUSE, 1 PARTY_TO. Evidence: This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). Evidence: The Supplier delivers the products below at these unit prices. [E1]

Sources:
  [E1] query result
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-citation-dark.png">
    <img src="../../images/flow/flow-citation-light.png" alt="Neo4j Browser graph. A blue document node leads to the gray section node Spend by vendor, which leads to a yellow chunk node and a green table node." width="760">
  </picture>
</p>

The place an answer cites: the document version, the section Spend by vendor, and the chunk and table in it. Query `examples/flow/queries/view-citation.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-citation.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-citation.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-citation -->
```text
Nodes drawn: 5
  Chunk           2
  Document        1
  Section         1
  Table           1
Relationships drawn: 4
  HAS_CHUNK       2
  HAS_SECTION     1
  HAS_TABLE       1
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- Each claim ends with a citation such as a chunk id, a page and a version, so a person can open the page.
- The rung (answer, warning, partial, could not answer) says how far to trust the text.
- The decline is as visible as the answer: it is the system declining to guess.

## Limits

- The default writer and router are rule-based. A question phrased with words the page does not use can decline even when the page has the answer: that is the checker being strict.
- A real language model writer is possible (`KG_ANSWER_MODEL`) but is tested with a fake post only.

## Proof

- Code: `src/kg_poc/docint/qa/service.py`, `src/kg_poc/docint/qa/policy.py`
- Test: `tests/unit/test_docint_qa.py`

Back to the stage guide: [Use and operate](../07-use-and-operate.md). All steps: [the document flow](../README.md).
