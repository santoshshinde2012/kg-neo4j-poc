# The document flow, step by step

One sample goes through every stage of the architecture: a mixed PDF (text, a table, a chart picture and a scanned page) and one contract. The output of each stage is the input of the next, every output is captured from a real run on a Mac, and a test keeps the guides identical to the saved files.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/stage-map-dark.svg">
    <img src="../images/stage-map-light.svg" alt="The seven stages of the architecture, left to right: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

| Stage | Guide | Boxes | In | Out |
|---|---|---|---|---|
| Business sources | [Business sources](01-business-sources.md) | PPT, PDF, DOCX, DOC, Excel, Text, CSV, JSON, XML, HTML, MD | the two sample files | files to check |
| Intake | [Intake](02-intake.md) | Detect type, Malware scan, Capture ACL | files | accepted files or review items |
| Content extraction | [Content extraction](03-content-extraction.md) | Text and layout, Equations, Forms, Images, Charts, OCR, Tables | accepted files | typed blocks |
| Understanding | [Understanding](04-understanding.md) | Vision model, Unified doc model, Chunking, PII redaction | typed blocks | masked chunks |
| Graph building | [Graph building](05-graph-building.md) | Ontology, Entities and relations, Entity resolution, Communities and reports | masked chunks | the entity graph |
| Knowledge stores | [Knowledge stores](06-knowledge-stores.md) | Knowledge graph, Vector index, Provenance and versions, Keyword index | chunks and the entity graph | one Neo4j database |
| Use and operate | [Use and operate](07-use-and-operate.md) | Hybrid retrieval, LLM answers with citations, Business users, Monitoring and re-ingest | a question | a cited answer |

## The sample

- `examples/flow/input/vendor-risk-review.pdf`: three pages. Page 1 has text, a list and a table of vendors, regions, spend and risk. Page 2 has a chart picture of spend by region. Page 3 is a scanned addendum with no text layer.
- `examples/flow/input/acme-supply-agreement-v2.md`: the Acme supply agreement, version 2, with a price table, a notice period and one contact line that holds an email and a phone number.
- `examples/flow/input/manifest.json`: ids, versions, valid dates and access groups.

The contract says `ABC Limited` and the PDF says `ABC Ltd`: the graph stages merge them, and the answer stage uses both documents.

Each guide has the same shape: a diagram of the stage, then one numbered step per box with its **Input**, the command to **Reproduce** it, its real **Output**, and the **Proof** (the code and the test). Each ends with advantages, limits and next steps.

## Run it yourself

```bash
./run.sh up
./run.sh docs ingest examples/flow/input
./run.sh docs graph build
./run.sh docs index
./run.sh docs ask "Which vendor carries the highest risk?"
```

To regenerate every captured output, the Neo4j Browser snapshots and these guides from scratch (about five minutes; it resets the demo data and needs Google Chrome for the snapshots):

```bash
./scripts/capture_flow.sh
```

Related: [the walkthrough](../walkthrough.md) follows one release of the appliance example; [article coverage](../article-coverage.md) maps every article point and every stage box to its code and test.
