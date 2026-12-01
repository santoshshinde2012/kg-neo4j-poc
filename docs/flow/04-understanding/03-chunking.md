# Understanding: Chunking

Step 3 of 4 in [Understanding](../04-understanding.md), part 4 of 7 in the [document flow](../README.md). Previous: [Understanding: Unified doc model](02-unified-doc-model.md). Next: [Understanding: PII redaction](04-pii-redaction.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-understanding-chunking-dark.svg">
    <img src="../../images/step-understanding-chunking-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Understanding stage, step 3 of 4: Chunking." width="760">
  </picture>
</p>

Sections are cut into chunks small enough to search and big enough to make sense. A table or a figure stays whole as an artifact and adds a short searchable summary chunk. Every chunk starts with a where-am-I line.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the thread's two files

`docs ingest` reads the folder, builds the chunks and stores them in Neo4j:

<!-- output: s4-ingest -->
```text
documents read: 2, sent to review: 0
  ACME-SUPPLY@2          markdown valid 2026-07-01 to now            5 sections, 6 chunks, 1 artifacts
  VENDOR-RISK-REVIEW@1   pdf   valid 2026-11-01 to now            4 sections, 7 chunks, 2 artifacts
  note: acme-supply-agreement-v2.md: masked 1 email, 1 phone before indexing (the source file is unchanged)
store: Document 2, Section 9, Chunk 13, Table 2, Figure 1, Form 0, NEXT 11
integrity: ok (4 rules)
```

## Command

```bash
./run.sh docs ingest examples/flow/input
./run.sh docs show --doc VENDOR-RISK-REVIEW@1
./run.sh docs show --doc ACME-SUPPLY@2
```

## Output

The seven chunks of the PDF: c003 and c006 are summaries of the table and the chart, c007 is the OCR'd scan:

<!-- output: s4-chunking-out -->
```text
VENDOR-RISK-REVIEW@1  Vendor Risk Review  (valid 2026-11-01 to now, parser pdf, sha256 d7cff0c0ce44)
  source access rules (enforced on every question): group:risk, group:procurement, fs-owner:santosh, fs-mode:-rw-r--r--
  c001 p.1 text  <Vendor Risk Review > Vendor risk review (page 1)>
      This review covers the three vendors under the supply agreement. Spend is in USD millions.
  c002 p.1 text  <Vendor Risk Review > Vendor risk review > 1. Vendors in scope (page 1)>
      - ABC Ltd supplies bearings - Globex supplies seals - Orion supplies sensors
  c003 p.1 table_summary  <Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)>
      Table with 3 rows. Columns: Vendor, Region, Spend, Risk. ABC Ltd | EU | 4.5 | Low Globex | US | 3.0 | Medium O
  c004 p.1 text  <Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)>
      Orion carries the highest risk because it is a single source for sensors.
  c005 p.2 text  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)>
      Figure 1 shows the spend in each region. Europe is the largest.
  c006 p.2 figure_summary  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)>
      Chart read from the picture by pairing printed numbers with their labels; check against the image. Data points
  c007 p.3 text  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>
      ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the
```

The six chunks of the contract, with the masking note and the access rules:

<!-- output: t4-chunking-acme -->
```text
ACME-SUPPLY@2  Acme Supply Agreement  (valid 2026-07-01 to now, parser markdown, sha256 ca24ee627ddc)
  source access rules (enforced on every question): group:procurement, group:legal, fs-owner:santosh, fs-mode:-rw-r--r--
  masked before indexing: 1 email, 1 phone
  c001 p.1 text  <Acme Supply Agreement > 1. Parties (page 1)>
      This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supp
  c002 p.1 text  <Acme Supply Agreement > 2. Products and price (page 1)>
      The Supplier delivers the products below at these unit prices. Prices are in US dollars and are fixed for the 
  c003 p.1 table_summary  <Acme Supply Agreement > 2. Products and price (page 1)>
      Table with 2 rows. Columns: Product, Unit price (USD), Minimum order. Widget-X | 13.50 | 500 Sensor-Y | 38.00 
  c004 p.1 text  <Acme Supply Agreement > 3. Notice period (page 1)>
      Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named i
  c005 p.2 text  <Acme Supply Agreement > 4. Approval and vendor list (page 2)>
      Orders above USD 10,000 need approval as per Policy 4.2. The approved vendor list is in Annex B.
  c006 p.2 text  <Acme Supply Agreement > 5. Delivery (page 2)>
      The Supplier delivers within 14 days of an order. Late delivery is reported to the Customer's buyer the same d
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-chunks-dark.png">
    <img src="../../images/flow/flow-chunks-light.png" alt="Neo4j Browser graph. Two blue document nodes, each joined to grey section nodes, which are joined to numbered yellow chunk nodes." width="760">
  </picture>
</p>

The chunks of each document hang from the section they came from, in reading order. Query `examples/flow/queries/view-chunks.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-chunks.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-chunks.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-chunks -->
```text
Nodes drawn: 24
  Chunk          13
  Section         9
  Document        2
Relationships drawn: 22
  HAS_CHUNK      13
  HAS_SECTION     9
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- Each chunk starts with `<Document > Section (page N)>`, which helps retrieval when the chunk's own words are short.
- `table_summary` and `figure_summary` chunks make a table and a chart findable by words, while the table itself stays whole.
- The contract's notice clause is its own chunk (`c004`), with the email and phone already masked.

## Limits

- The where-am-I line helps retrieval, but it cannot add a fact the page does not state.

## Proof

- Code: `src/kg_poc/docint/chunking.py`
- Test: `tests/unit/test_docint_chunking.py`

Back to the stage guide: [Understanding](../04-understanding.md). All steps: [the document flow](../README.md).
