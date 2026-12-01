# Knowledge stores: Provenance and versions

Step 3 of 4 in [Knowledge stores](../06-knowledge-stores.md), part 6 of 7 in the [document flow](../README.md). Previous: [Knowledge stores: Vector index](02-vector-index.md). Next: [Knowledge stores: Keyword index](04-keyword-index.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-knowledge-stores-provenance-and-versions-dark.svg">
    <img src="../../images/step-knowledge-stores-provenance-and-versions-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Knowledge stores stage, step 3 of 4: Provenance and versions." width="760">
  </picture>
</p>

Every document is a version with valid dates, and every chunk keeps its page, box and where-am-I line. A question can ask what was true on a date, and an answer cites the version it used.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the manifest gives the contract version 2 from 2026-07-01 and the review version 1 from 2026-11-01

What `docs ingest` stored:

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
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/provenance.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/documents.cypher
./run.sh docs show --as-of 2026-06-01
./run.sh docs show --as-of 2026-12-01
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/chunks.cypher
```

## Output

The scanned addendum's chunk with its document, valid date, page and box:

<!-- output: s6-provenance-cypher -->
```text
document, valid_from, section, page, box, text
"VENDOR-RISK-REVIEW@1", "2026-11-01", "3. Spend by region", 3, [0.09, 0.1269, 0.7149, 0.1528], "ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year."
```

The documents with their valid dates:

<!-- output: s6-documents-cypher -->
```text
id, type, parser, valid_from, valid_to, sha256
"ACME-SUPPLY@2", "markdown", "markdown", "2026-07-01", NULL, "ca24ee627ddc"
"VENDOR-RISK-REVIEW@1", "pdf", "pdf", "2026-11-01", NULL, "d7cff0c0ce44"
```

The same corpus as of two dates; the contract is not yet valid in June:

<!-- output: s6-asof -->
```text
$ ./run.sh docs show --as-of 2026-06-01
documents valid on 2026-06-01: 0

$ ./run.sh docs show --as-of 2026-12-01
documents valid on 2026-12-01: 2
  ACME-SUPPLY@2          Acme Supply Agreement  (valid 2026-07-01 to now)
  VENDOR-RISK-REVIEW@1   Vendor Risk Review  (valid 2026-11-01 to now)
```

The PDF's chunks with their where-am-I lines:

<!-- output: s6-chunks-cypher -->
```text
chunk, kind, page, where_am_i
"VENDOR-RISK-REVIEW@1:c001", "text", 1, "Vendor Risk Review > Vendor risk review (page 1)"
"VENDOR-RISK-REVIEW@1:c002", "text", 1, "Vendor Risk Review > Vendor risk review > 1. Vendors in scope (page 1)"
"VENDOR-RISK-REVIEW@1:c003", "table_summary", 1, "Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)"
"VENDOR-RISK-REVIEW@1:c004", "text", 1, "Vendor Risk Review > Vendor risk review > 2. Spend by vendor (page 1)"
"VENDOR-RISK-REVIEW@1:c005", "text", 2, "Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-RISK-REVIEW@1:c006", "figure_summary", 2, "Vendor Risk Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-RISK-REVIEW@1:c007", "text", 3, "Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)"
```

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-provenance-dark.png">
    <img src="../../images/flow/flow-provenance-light.png" alt="Neo4j Browser graph. One yellow chunk node joined to its gray section node and its blue document node." width="760">
  </picture>
</p>

The trail from one chunk back to its section and the exact document version that holds it. Query `examples/flow/queries/view-provenance.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-provenance.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-provenance.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-provenance -->
```text
Nodes drawn: 3
  Chunk           1
  Document        1
  Section         1
Relationships drawn: 2
  HAS_CHUNK       1
  HAS_SECTION     1
```

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- `ACME-SUPPLY@2` is a version: a new version is a new document, so old answers still point to the text they used.
- On `2026-06-01` no document is valid yet; on `2026-12-01` both are.
- The OCR'd chunk still knows its page and box, so a citation can point to the scan.

## Limits

- Valid dates come from the manifest; a file without one has no valid-from date.

## Proof

- Code: `src/kg_poc/adapters/neo4j_docint.py`, `src/kg_poc/docint/model.py`
- Test: `tests/integration/test_neo4j_adapters.py`

Back to the stage guide: [Knowledge stores](../06-knowledge-stores.md). All steps: [the document flow](../README.md).
