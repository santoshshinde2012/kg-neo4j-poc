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

## Every step

Each box of each stage has a guide of its own: why the step exists, a diagram, the real input, the exact command, the real output, what to notice, where the POC stops and the proof. They are in `docs/flow/<stage>/NN-<step>.md`.

<!-- steps:begin -->
### Business sources

| Step | Guide | What it shows |
|---|---|---|
| 1 | [PPT](01-business-sources/01-ppt.md) | A PowerPoint deck is read slide by slide. |
| 2 | [PDF](01-business-sources/02-pdf.md) | A PDF is the hardest source: text, tables, pictures and sometimes only a scan. |
| 3 | [DOCX, DOC](01-business-sources/03-docx-doc.md) | A Word contract holds more than its visible text: comments, tracked changes, footnotes, equations, charts, headers and text that is hidden. |
| 4 | [Excel](01-business-sources/04-excel.md) | A workbook is a set of sheets. |
| 5 | [Text](01-business-sources/05-text.md) | A plain text file has no styling, so structure is inferred: a numbered or capitalized line is a heading, dashes are a list, and the rest are paragraphs. |
| 6 | [CSV, JSON, XML](01-business-sources/06-csv-json-xml.md) | CSV, JSON and XML are already data, so each becomes a table. |
| 7 | [HTML, MD](01-business-sources/07-html-md.md) | HTML and Markdown are web and wiki text. |

### Intake

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Detect type](02-intake/01-detect-type.md) | The extension on a file is a claim, not a fact. |
| 2 | [Malware scan](02-intake/02-malware-scan.md) | Every file is scanned before it is read. |
| 3 | [Capture ACL](02-intake/03-capture-acl.md) | A document carries its source's access rules from the first minute: what the manifest says, plus the owner and permission bits on disk. |

### Content extraction

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Text and layout](03-content-extraction/01-text-and-layout.md) | Text comes out with its structure: headings by font size, lists, and the repeated header and footer set apart as metadata. |
| 2 | [Equations](03-content-extraction/02-equations.md) | An equation is kept whole as an `equation` block, so a formula is not chopped into words. |
| 3 | [Forms](03-content-extraction/03-forms.md) | A fillable PDF form keeps its fields as data: the name of each field and what is in it, so `insured: checked` can be answered and not lost as drawing. |
| 4 | [Images](03-content-extraction/04-images.md) | A picture is found with its box on the page. |
| 5 | [Charts](03-content-extraction/05-charts.md) | A chart picture is read by pairing the numbers printed on it with their labels. |
| 6 | [OCR](03-content-extraction/06-ocr.md) | A page that is a picture of text, a scan, has no text layer. |
| 7 | [Tables](03-content-extraction/07-tables.md) | A table is detected from aligned columns and kept whole, with its header row, so a number is read from its cell and not from a sentence. |

### Understanding

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Vision model](04-understanding/01-vision-model.md) | A vision model, when one is set, describes pictures that OCR cannot. |
| 2 | [Unified doc model](04-understanding/02-unified-doc-model.md) | Every reader's blocks become the same thing: a Document with its version, valid dates, parser, hash and access rules, and a tree of Sections. |
| 3 | [Chunking](04-understanding/03-chunking.md) | Sections are cut into chunks small enough to search and big enough to make sense. |
| 4 | [PII redaction](04-understanding/04-pii-redaction.md) | Emails, phone numbers, national ids, card numbers and IBANs are replaced by labels before any chunk or index is built. |

### Graph building

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Ontology](05-graph-building/01-ontology.md) | The ontology is the vocabulary: 13 kinds of thing and a short list of relations. |
| 2 | [Entities and relations](05-graph-building/02-entities-and-relations.md) | The extractor finds mentions in each chunk, the checker removes anything the ontology does not allow, and each fact keeps the sentence and chunk that support it. |
| 3 | [Entity resolution](05-graph-building/03-entity-resolution.md) | The same thing written two ways is merged in layers: exact ids, normalized names, then a judge for the rest, with a review queue for pairs it cannot decide. |
| 4 | [Communities and reports](05-graph-building/04-communities-and-reports.md) | Entities that link to each other are grouped (Louvain, in pure Python) and each group gets a short report. |

### Knowledge stores

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Knowledge graph](06-knowledge-stores/01-knowledge-graph.md) | Documents, sections, chunks, mentions, entities, facts and communities are nodes and relationships in one graph, so a question can walk from an answer to its page. |
| 2 | [Vector index](06-knowledge-stores/02-vector-index.md) | Each chunk is turned into a vector and stored with the name of the model that made it, in a Neo4j vector index. |
| 3 | [Provenance and versions](06-knowledge-stores/03-provenance-and-versions.md) | Every document is a version with valid dates, and every chunk keeps its page, box and where-am-I line. |
| 4 | [Keyword index](06-knowledge-stores/04-keyword-index.md) | A full-text index finds the exact word, which is what a clause number or a product code needs and a vector search can miss. |

### Use and operate

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Hybrid retrieval](07-use-and-operate/01-hybrid-retrieval.md) | Keyword and vector results are combined by reciprocal rank fusion, and the best are re-ranked. |
| 2 | [LLM answers with citations](07-use-and-operate/02-llm-answers-with-citations.md) | A router picks a path (simple fact, table, linked, whole collection), evidence is gathered, and claims are written and checked against their evidence. |
| 3 | [Business users](07-use-and-operate/03-business-users.md) | A person gets the answer text, the rung, the sources with page and version, and one tap to say it was good or wrong. |
| 4 | [Monitoring and re-ingest](07-use-and-operate/04-monitoring-and-reingest.md) | Metrics, the gap log and the audit trail show how the system is doing. |
<!-- steps:end -->

## The sample

- `examples/flow/input/vendor-risk-review.pdf`: three pages. Page 1 has text, a list and a table of vendors, regions, spend and risk. Page 2 has a chart picture of spend by region. Page 3 is a scanned addendum with no text layer.
- `examples/flow/input/acme-supply-agreement-v2.md`: the Acme supply agreement, version 2, with a price table, a notice period and one contact line that holds an email and a phone number.
- `examples/flow/input/manifest.json`: ids, versions, valid dates and access groups.
- `examples/flow/steps/page-features.pdf`: one page with an equation, a table, a chart picture and two form fields, used by the content-extraction step guides. `data/docint/types/` holds one small file per format for the business-source guides.

The contract says `ABC Limited` and the PDF says `ABC Ltd`: the graph stages merge them, and the answer stage uses both documents.

Each guide has the same shape: a diagram of the stage, then one numbered step per box with its **Input**, the command to **Reproduce** it, its real **Output**, and the **Proof** (the code and the test). Each ends with advantages, limits and next steps.

The step guides go one level deeper, one page per box: a diagram with the box lit, the **Input**, the exact **Command**, the real **Output**, **What to notice**, **Limits** (where the POC stops, said plainly) and the **Proof**. Where the POC cannot do a step (handwriting, vector charts, PDF equations, a real vision model, ClamAV signatures on this machine) the page shows the honest current output and says so.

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
