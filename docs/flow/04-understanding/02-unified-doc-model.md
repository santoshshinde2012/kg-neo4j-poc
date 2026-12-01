# Understanding: Unified doc model

Step 2 of 4 in [Understanding](../04-understanding.md), part 4 of 7 in the [document flow](../README.md). Previous: [Understanding: Vision model](01-vision-model.md). Next: [Understanding: Chunking](03-chunking.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-understanding-unified-doc-model-dark.svg">
    <img src="../../images/step-understanding-unified-doc-model-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Understanding stage, step 2 of 4: Unified doc model." width="760">
  </picture>
</p>

Every reader's blocks become the same thing: a Document with its version, valid dates, parser, hash and access rules, and a tree of Sections. Later stages read this shape and never care which format a file was.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the thread's two files and their manifest

The blocks found in three text files, before the model (counts by kind):

<!-- output: s1-md-out -->
```text
examples/flow/input/acme-supply-agreement-v2.md
  true type: markdown   reader: markdown   blocks: 12 (heading 6, paragraph 5, table 1)
data/docint/types/vendor-onboarding.html
  true type: html   reader: html   blocks: 8 (footer 1, header 1, heading 1, list 1, paragraph 3, table 1)
data/docint/types/risk-scoring.md
  true type: markdown   reader: markdown   blocks: 4 (equation 1, heading 1, paragraph 2)
```

## Command

```bash
sources_md_out
uv run python scripts/flow_probe.py unified examples/flow/input
```

## Output

Two documents, their sections, the access rules and the masked-data counts:

<!-- output: s4-unified-out -->
```text
{"id": "ACME-SUPPLY@2", "title": "Acme Supply Agreement", "type": "markdown", "parser": "markdown", "valid_from": "2026-07-01", "valid_to": null, "sha256": "ca24ee627ddc", "access_rules": ["group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "personal_data_masked": {"email": 1, "phone": 1}}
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

## In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/flow/flow-lexical-graph-dark.png">
    <img src="../../images/flow/flow-lexical-graph-light.png" alt="Neo4j Browser graph. Two blue document nodes, each joined to grey section nodes, which are joined to yellow chunk nodes, green table nodes and pink figure nodes." width="760">
  </picture>
</p>

The unified document model as stored: each document, its sections, and the chunks, tables and figures on them. Query `examples/flow/queries/view-lexical.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/view-lexical.cypher
uv run python scripts/view_counts.py examples/flow/queries/view-lexical.cypher
```

What the picture draws, counted from the same query:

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

To open it in Neo4j Browser yourself, follow [the views guide](../../graph-views.md).

## What to notice

- A PDF and a Markdown file now look alike: an `id` with a version, `valid_from`, a `sha256` and `access_rules`.
- Sections come from headings and carry their page, so `3. Notice period` is on page 1 and `4. Approval` on page 2.
- `personal_data_masked` counts the emails and phones masked in the contract; the PDF has none.

## Limits

- The model is built from what the readers return: a document the readers cannot read has no model, and goes to the review queue.

## Proof

- Code: `src/kg_poc/docint/model.py`, `src/kg_poc/docint/pipeline.py`
- Test: `tests/unit/test_docint_pipeline.py`

Back to the stage guide: [Understanding](../04-understanding.md). All steps: [the document flow](../README.md).
