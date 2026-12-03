# Understanding

Part 4 of 7 in the [document flow](README.md). Previous: [Content extraction](03-content-extraction.md). Next: [Graph building](05-graph-building.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow-understanding-dark.svg">
    <img src="../images/flow-understanding-light.svg" alt="Stage diagram: typed blocks pass through the vision model, become one unified document model, are cut into chunks, and have personal data masked, ending as masked chunks." width="760">
  </picture>
</p>

Understanding turns blocks into one model that every later stage shares: a Document with Sections, and Chunks
with a "where am I" line in front. In the code, personal data is masked on the blocks just before the chunks are built, so
no chunk, index or answer ever holds the raw value. The last command of this stage, `docs ingest`, also writes the result to
Neo4j.

Every output below was captured from a real run on the sample (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

<!-- stage-facts:begin -->
- **In:** The typed blocks.
- **Out:** One document model and masked chunks, written to Neo4j with their where-am-I lines.
- **Command:** `./run.sh docs ingest <folder>`
<!-- stage-facts:end -->

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Vision model](04-understanding/01-vision-model.md) | A vision model, when one is set, describes pictures that OCR cannot. |
| 2 | [Unified doc model](04-understanding/02-unified-doc-model.md) | Every reader's blocks become the same thing: a Document with its version, valid dates, parser, hash and access rules, and a tree of Sections. |
| 3 | [Chunking](04-understanding/03-chunking.md) | Sections are cut into chunks small enough to search and big enough to make sense. |
| 4 | [PII redaction](04-understanding/04-pii-redaction.md) | Emails, phone numbers, national ids, card numbers and IBANs are replaced by labels before any chunk or index is built. |
<!-- steps:end -->

## Step 1: Vision model

A vision model, when one is configured, describes pictures that OCR cannot. Here none is configured, so the chart reader falls back to pairing printed numbers with labels. The command shows which readers are active.

**Input**

The figure block from the chart step:

<!-- output: s3-charts-out -->
```text
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

**Reproduce**

```bash
uv run python scripts/flow_probe.py vision examples/flow/input/vendor-risk-review.pdf
```

**Output**

The model setting, the chart readers in order, the OCR engine, and the result:

<!-- output: s4-vision-out -->
```text
vision model (KG_VISION_MODEL): not set
chart readers, in order: OcrPairedChart
OCR engine (KG_OCR=auto): AppleVisionOcr
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

> The Ollama vision path is tested with a fake HTTP post only; no model was run for this guide.

<!-- graph:begin -->
**In the graph**

Not applicable: The vision model reads a picture and returns text in memory; the text is stored later in a Figure node, which the view of the unified document model shows.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/adapters/docint/ollama_chart.py`, `src/kg_poc/docint/charts/chain.py`
- Test: `tests/unit/test_docint_pdf.py`

## Step 2: Unified doc model

Every reader's blocks become the same thing: a Document record with its version, valid dates, parser, hash and access rules, and a tree of Sections. This is the shape later stages read.

**Input**

The blocks of both thread files (step counts):

<!-- output: s1-md-out -->
```text
examples/flow/input/acme-supply-agreement-v2.md
  true type: markdown   reader: markdown   blocks: 12 (heading 6, paragraph 5, table 1)
data/docint/types/vendor-onboarding.html
  true type: html   reader: html   blocks: 8 (footer 1, header 1, heading 1, list 1, paragraph 3, table 1)
data/docint/types/risk-scoring.md
  true type: markdown   reader: markdown   blocks: 4 (equation 1, heading 1, paragraph 2)
```

**Reproduce**

```bash
uv run python scripts/flow_probe.py unified examples/flow/input
```

**Output**

Two documents, their sections, the access rules and the masked-data counts:

<!-- output: s4-unified-out -->
```text
{"id": "ACME-SUPPLY@2", "title": "Acme Supply Agreement", "type": "markdown", "parser": "markdown", "valid_from": "2026-07-01", "valid_to": null, "sha256": "3e54c8af301f", "access_rules": ["group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "personal_data_masked": {"email": 1, "phone": 1}}
  ACME-SUPPLY@2:s1  level 2  page 1  1. Parties
  ACME-SUPPLY@2:s2  level 2  page 1  2. Products and price
  ACME-SUPPLY@2:s3  level 2  page 1  3. Notice period
  ACME-SUPPLY@2:s4  level 2  page 2  4. Approval and vendor list
  ACME-SUPPLY@2:s5  level 2  page 2  5. Delivery
{"id": "VENDOR-RISK-REVIEW@1", "title": "Vendor Risk Review", "type": "pdf", "parser": "pdf", "valid_from": "2026-11-01", "valid_to": null, "sha256": "d7cff0c0ce44", "access_rules": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "personal_data_masked": {}}
  VENDOR-RISK-REVIEW@1:s1  level 1  page 1  Vendor risk review
  VENDOR-RISK-REVIEW@1:s2  level 2  page 1  1. Vendors in scope
  VENDOR-RISK-REVIEW@1:s3  level 2  page 1  2. Spend by vendor
  VENDOR-RISK-REVIEW@1:s4  level 2  page 2  3. Spend by region
note: acme-supply-agreement-v2.md: masked 1 email, 1 phone before indexing (the source file is unchanged)
```

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-lexical-graph-dark.png">
    <img src="../images/flow/flow-lexical-graph-light.png" alt="Neo4j Browser graph. Two blue document nodes, each joined to gray section nodes, which are joined to yellow chunk nodes, green table nodes and pink figure nodes." width="700">
  </picture>
</p>

The unified document model as stored: each document, its sections, and the chunks, tables and figures on them. Query `examples/flow/queries/view-lexical.cypher`; counted from it:

<!-- output: view-counts-lexical -->
```text
Nodes drawn: 27
  Chunk          13
  Section         9
  Document        2
  Table           2
  Figure          1
Relationships drawn: 25
  HAS_CHUNK      13
  HAS_SECTION     9
  HAS_TABLE       2
  HAS_FIGURE      1
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/model.py`, `src/kg_poc/docint/pipeline.py`
- Test: `tests/unit/test_docint_pipeline.py`

## Step 3: Chunking

Sections are cut into chunks small enough to search and big enough to make sense. Tables and figures stay whole as artifacts and add a short searchable summary chunk. Every chunk starts with a where-am-I line such as `Vendor Risk Review > 2. Spend by vendor (page 1)`.

**Input**

The documents and sections from the unified model, read from the folder by `docs ingest`:

<!-- output: s4-unified-out -->
```text
{"id": "ACME-SUPPLY@2", "title": "Acme Supply Agreement", "type": "markdown", "parser": "markdown", "valid_from": "2026-07-01", "valid_to": null, "sha256": "3e54c8af301f", "access_rules": ["group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "personal_data_masked": {"email": 1, "phone": 1}}
  ACME-SUPPLY@2:s1  level 2  page 1  1. Parties
  ACME-SUPPLY@2:s2  level 2  page 1  2. Products and price
  ACME-SUPPLY@2:s3  level 2  page 1  3. Notice period
  ACME-SUPPLY@2:s4  level 2  page 2  4. Approval and vendor list
  ACME-SUPPLY@2:s5  level 2  page 2  5. Delivery
{"id": "VENDOR-RISK-REVIEW@1", "title": "Vendor Risk Review", "type": "pdf", "parser": "pdf", "valid_from": "2026-11-01", "valid_to": null, "sha256": "d7cff0c0ce44", "access_rules": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "personal_data_masked": {}}
  VENDOR-RISK-REVIEW@1:s1  level 1  page 1  Vendor risk review
  VENDOR-RISK-REVIEW@1:s2  level 2  page 1  1. Vendors in scope
  VENDOR-RISK-REVIEW@1:s3  level 2  page 1  2. Spend by vendor
  VENDOR-RISK-REVIEW@1:s4  level 2  page 2  3. Spend by region
note: acme-supply-agreement-v2.md: masked 1 email, 1 phone before indexing (the source file is unchanged)
```

**Reproduce**

```bash
./run.sh docs ingest examples/flow/input
./run.sh docs show --doc VENDOR-RISK-REVIEW@1
```

**Output**

What `docs ingest` stored (documents, sections, chunks, tables, figures):

<!-- output: s4-ingest -->
```text
documents read: 2, sent to review: 0
  ACME-SUPPLY@2          markdown valid 2026-07-01 to now            5 sections, 6 chunks, 1 artifacts
  VENDOR-RISK-REVIEW@1   pdf   valid 2026-11-01 to now            4 sections, 7 chunks, 2 artifacts
  note: acme-supply-agreement-v2.md: masked 1 email, 1 phone before indexing (the source file is unchanged)
store: Document 2, Section 9, Chunk 13, Table 2, Figure 1, Form 0, NEXT 11
integrity: ok (4 rules)
```

The seven chunks of the PDF, with the where-am-I line and the page of each. c007 is the OCR'd scan:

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

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-chunks-dark.png">
    <img src="../images/flow/flow-chunks-light.png" alt="Neo4j Browser graph. Two blue document nodes, each joined to gray section nodes, which are joined to numbered yellow chunk nodes." width="700">
  </picture>
</p>

The chunks of each document hang from the section they came from, in reading order. Query `examples/flow/queries/view-chunks.cypher`; counted from it:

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
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/chunking.py`
- Test: `tests/unit/test_docint_chunking.py`

## Step 4: PII redaction

Emails, phone numbers, national ids, card numbers and IBANs are replaced by labels before any chunk or index is built. The source file is not changed.

**Input**

The line in the thread's contract that holds personal data:

<!-- output: s4-pii-in -->
```text
20:Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in
```

**Reproduce**

```bash
./run.sh docs redact "The contract owner is Santosh Shinde (santosh.shinde@acme.example, +91 98765 43210)."
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/pii-chunk.cypher
```

**Output**

The masking on its own, then the chunk as it is stored. The name is not masked because the captures run with the offline fallbacks (`KG_MODELS=offline`), which use only the patterns listed above.

<!-- output: s4-pii-out -->
```text
The contract owner is Santosh Shinde ([email]@acme.example, [phone]).
masked: 1 email, 1 phone

chunk, text_as_stored
"ACME-SUPPLY@2:c004", "Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A. The contract owner is Santosh Shinde ([email]@acme.example, [phone])."
```

> With the local models (`./run.sh models`) a spaCy name model also masks the name as `[name]`. The offline fallback used for these captures finds the patterns only.

<!-- graph:begin -->
**In the graph**

Not applicable: The masking changes the text of a chunk before it is written, so the graph never holds the original; it adds no node or relationship of its own.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/privacy/redaction.py`
- Test: `tests/unit/test_docint_protect.py`

<!-- stage-graph:begin -->
## In the graph

| Step | Picture | Nodes drawn | Relationships drawn |
|---|---|---|---|
| 1. Vision model | not applicable, see the step | - | - |
| 2. Unified doc model | `flow-lexical-graph` | 27 | 25 |
| 3. Chunking | `flow-chunks` | 24 | 22 |
| 4. PII redaction | not applicable, see the step | - | - |
<!-- stage-graph:end -->

## Advantages

- One model for every file type, so search, graph and answers are written once.
- Every chunk carries its provenance: document, version, page, box, parser and a where-am-I line.
- Personal data is masked before anything is indexed, and the original file is left alone.

## Limits

- Offline, masking is pattern-based: it finds emails, phones and ids, not names; the spaCy model of `./run.sh models` adds names.
- The chunk's where-am-I line helps retrieval but cannot add facts the page does not state.
- No vision model ran for this guide; pictures with no printed text stay figures.

## Next steps

[Graph building](05-graph-building.md) finds the things and links inside the chunks.
