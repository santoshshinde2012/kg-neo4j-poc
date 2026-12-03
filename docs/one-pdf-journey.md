# One PDF, from the file to a cited answer

See also: [the flow guides](flow/README.md), [document types](document-types.md), [the stage checklist](stage-checklist.md) and the [README](../README.md).

This page follows ONE PDF through the whole proof of concept: from the file on disk, through reading, chunking, indexing,
entity extraction and resolution, into a Neo4j knowledge graph; then how that graph is drawn, how it is searched, how a
question is answered with a citation back to the page and the chunk, how the result is checked, and how the document is
re-run, updated and removed. There are thirteen stages. Each has a diagram, the real command, the real output and the
limits.

The PDF is small and holds every content type the reader meets: headings, paragraphs, a list, a table, a picture chart
with a caption, a footnote, a link, two columns, a scanned page, an equation and a chart drawn as shapes. Where the proof
of concept does not handle one of them, the page says so and shows what it does instead.

Every output below was captured from a real run (`scripts/capture_one_pdf.sh`), and a test checks that this page still
matches the saved files in `examples/one-pdf/output/`. Nothing on this page is typed in by hand. The Neo4j Browser
screenshots are taken from the same run, and each names the Cypher query in `examples/one-pdf/queries/` that makes it.

## Contents

1. [The inserted graph at a glance](#the-inserted-graph-at-a-glance)
2. [The journey at a glance](#the-journey-at-a-glance)
   - [How the thirteen stages map to the seven](#how-the-thirteen-stages-map-to-the-seven-stages-of-the-flow)
3. [Stage 1: the input PDF and its content types](#stage-1-the-input-pdf-and-its-content-types)
4. [Stage 2: scan and intake](#stage-2-scan-and-intake)
5. [Stage 3: parse into typed elements](#stage-3-parse-into-typed-elements)
6. [Stage 4: chunk and write the document graph](#stage-4-chunk-and-write-the-document-graph)
7. [Stage 5: embed and index](#stage-5-embed-and-index)
8. [Stage 6: extract entities and relations](#stage-6-extract-entities-and-relations)
9. [Stage 7: resolve entities](#stage-7-resolve-entities)
10. [Stage 8: load and schema in Neo4j](#stage-8-load-and-schema-in-neo4j)
11. [Stage 9: present and visualize the graph](#stage-9-present-and-visualize-the-graph)
12. [Stage 10: retrieve](#stage-10-retrieve)
13. [Stage 11: answer with citations](#stage-11-answer-with-citations)
14. [Stage 12: evaluate](#stage-12-evaluate)
15. [Stage 13: re-run, update and remove](#stage-13-re-run-update-and-remove)
16. [Content types at every stage](#content-types-at-every-stage)
17. [What it does not do](#what-it-does-not-do)
18. [Run it yourself](#run-it-yourself)

## The inserted graph at a glance

This is the graph that the one PDF leaves in Neo4j, drawn by Neo4j Browser: the document, its sections, chunks, table and
figure, the mentions, the entities and the facts between them, and the communities. Each stage below shows the part of it
that the stage inserts, with the query that draws it and a count of what is drawn.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-whole-graph-dark.png">
    <img src="images/one-pdf/one-pdf-whole-graph-light.png" alt="Neo4j Browser graph of everything the one PDF put in the database. A blue document node leads to gray section nodes, then to yellow chunk nodes, a green table node and a pink figure node. Chunks lead to small gray mention nodes, which resolve to purple entity nodes such as Orion Ltd, ABC Ltd and Sensor-Y, and two red community nodes gather the entities." width="900">
  </picture>
</p>

Everything in one picture. Query `examples/one-pdf/queries/view-whole-graph.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-whole-graph.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-whole-graph.cypher
```

What the picture draws, counted from the same query (the same table is under stage 9):

<!-- output: view-counts-whole-graph -->
```text
Nodes drawn: 57
  Mention        21
  Entity         15
  Chunk          10
  Section         6
  Community       2
  Document        1
  Figure          1
  Table           1
Relationships drawn: 72
  HAS_MENTION    21
  RESOLVES_TO    21
  HAS_CHUNK      10
  HAS_SECTION     6
  IN_COMMUNITY    6
  SUPPLIES        5
  HAS_FIGURE      1
  HAS_TABLE       1
  SAME_AS         1
```

| Label | Color | Caption | Inserted in |
|---|---|---|---|
| `Document`, `Section`, `Chunk`, `Table`, `Figure` | blue, gray, yellow, green, pink | title, title, order, label, label | [Stage 4](#stage-4-chunk-and-write-the-document-graph) |
| `Mention`, `Entity` | light gray, purple | the words, name | [Stage 6](#stage-6-extract-entities-and-relations) |
| `SAME_AS` links, `Community` | (arrow), red | (type), title | [Stage 7](#stage-7-resolve-entities) |

The views guide has the [steps to open each view yourself](graph-views.md#open-a-view-yourself).

## The journey at a glance

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-journey-dark.svg">
    <img src="images/one-pdf/one-pdf-journey-light.svg" alt="The end-to-end journey of one PDF into a knowledge graph in thirteen stages: the input PDF, scan, parse, chunk, embed, extract, resolve, load into Neo4j, visualize, retrieve, answer with citations, evaluate, and re-run, update or remove." width="900">
  </picture>
</p>

| Stage | What happens | Where it is shown |
|---|---|---|
| 1. Input | One PDF and a manifest with its id, version and valid-from date | [Stage 1](#stage-1-the-input-pdf-and-its-content-types) |
| 2. Scan | The file is hashed, its true type is read from the bytes, it is checked and its access rules are copied | [Stage 2](#stage-2-scan-and-intake) |
| 3. Parse | Each page becomes typed elements with a page and a box | [Stage 3](#stage-3-parse-into-typed-elements) |
| 4. Chunk | Elements become sections and chunks, written to Neo4j | [Stage 4](#stage-4-chunk-and-write-the-document-graph) |
| 5. Embed | Each chunk gets a vector and a keyword entry | [Stage 5](#stage-5-embed-and-index) |
| 6. Extract | Entities and relations are found in each chunk, each with its sentence | [Stage 6](#stage-6-extract-entities-and-relations) |
| 7. Resolve | The same thing written two ways becomes one entity, with a link that can be undone | [Stage 7](#stage-7-resolve-entities) |
| 8. Load | The schema, the constraints, the indexes and the counts in Neo4j | [Stage 8](#stage-8-load-and-schema-in-neo4j) |
| 9. Present | The graph drawn in Neo4j Browser | [Stage 9](#stage-9-present-and-visualize-the-graph) |
| 10. Retrieve | Keyword, vector, hybrid, re-rank and a walk over the graph | [Stage 10](#stage-10-retrieve) |
| 11. Answer | A routed, checked answer that cites the page and the chunk | [Stage 11](#stage-11-answer-with-citations) |
| 12. Evaluate | Integrity, entity, search and answer checks | [Stage 12](#stage-12-evaluate) |
| 13. Lifecycle | Re-run, update to a new version, remove | [Stage 13](#stage-13-re-run-update-and-remove) |

The stages run in this order in the code: `docs ingest` does stages 2 to 4, `docs index` does stage 5 and
`docs graph build` does stages 6 and 7. Stage 8 is what those three commands left in Neo4j, stage 9 reads it, and stages
10 to 12 use it. The page follows the logical order and says where the command order differs.

Every command that asks or searches needs to know who is asking: run `export KG_USER=analyst KG_GROUPS=procurement,legal,risk,finance`
once in your shell (the sample files are labeled for those groups; [protection](protection.md) says how the rules work).
`scripts/capture_one_pdf.sh` sets it for you.

## How the thirteen stages map to the seven stages of the flow

The [document flow](flow/README.md) describes the same path as seven stages of the architecture; this page follows one PDF in thirteen. Each row says which stage of one view is which stage of the other, the command that does it and what comes out.

| Document flow (7 stages) | One PDF (13 stages) | Command that does it | What comes out |
|---|---|---|---|
| 1. [Business sources](flow/01-business-sources.md) | [1. Input](#stage-1-the-input-pdf-and-its-content-types) | the files and `manifest.json` in a folder | files to check |
| 2. [Intake](flow/02-intake.md) | [2. Scan](#stage-2-scan-and-intake) | `./run.sh docs ingest <folder>` | an accepted file, or a review item with a reason |
| 3. [Content extraction](flow/03-content-extraction.md) | [3. Parse](#stage-3-parse-into-typed-elements) | `./run.sh docs ingest <folder>` | typed blocks with a page and a box |
| 4. [Understanding](flow/04-understanding.md) | [4. Chunk](#stage-4-chunk-and-write-the-document-graph) | `./run.sh docs ingest <folder>` | one document model, masked chunks, written to Neo4j |
| 6. [Knowledge stores](flow/06-knowledge-stores.md) (vector and keyword index) | [5. Embed](#stage-5-embed-and-index) | `./run.sh docs index` | a vector and a keyword entry for each chunk |
| 5. [Graph building](flow/05-graph-building.md) | [6. Extract](#stage-6-extract-entities-and-relations) and [7. Resolve](#stage-7-resolve-entities) | `./run.sh docs graph build` | the entity graph, merges that can be undone, communities |
| 6. [Knowledge stores](flow/06-knowledge-stores.md) | [8. Load](#stage-8-load-and-schema-in-neo4j) and [9. Present](#stage-9-present-and-visualize-the-graph) | what the three commands above left in Neo4j, read in Neo4j Browser | schema, constraints, indexes, counts and the drawn graph |
| 7. [Use and operate](flow/07-use-and-operate.md) | [10. Retrieve](#stage-10-retrieve) | `./run.sh docs search "<query>"` | ranked chunks |
| 7. [Use and operate](flow/07-use-and-operate.md) | [11. Answer](#stage-11-answer-with-citations) | `./run.sh docs ask "<question>"` | a cited answer on one rung of the ladder |
| 7. [Use and operate](flow/07-use-and-operate.md) | [12. Evaluate](#stage-12-evaluate) | `./run.sh docs graph eval`, `docs search-eval`, `docs ask-eval`, `docs quality`, `docs canary`, `docs metrics` | entity, search and answer scores, a canary result and the metrics |
| 7. [Use and operate](flow/07-use-and-operate.md) | [13. Lifecycle](#stage-13-re-run-update-and-remove) | `./run.sh docs reingest`, `docs delete` | only what changed is rebuilt; a removed document leaves nothing behind |


## Stage 1: the input PDF and its content types

Stage 1 of 13. **In:** The PDF file and `manifest.json`. **Out:** A file with an id, a version and a valid-from date, ready to scan. Previous: [the journey at a glance](#the-journey-at-a-glance). Next: [Stage 2](#stage-2-scan-and-intake). Flow guide: [Business sources](flow/01-business-sources.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-input-dark.svg">
    <img src="images/one-pdf/one-pdf-input-light.svg" alt="The content types on the four pages of the sample PDF. Page 1 has a heading, a paragraph, a list, a table, a caption, a footnote, a link, and a header and footer. Page 2 has a picture chart, a chart drawn as shapes and an equation. Page 3 has two columns. Page 4 is a scanned page. Colors show handled, partly handled and not handled." width="900">
  </picture>
</p>

`examples/one-pdf/input/vendor-review.pdf` has four pages. It is built by code (`scripts/make_one_pdf_sample.py`) so it is
the same every time, and `manifest.json` beside it gives the document an id, a version and a valid-from date.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/input-pages-dark.png">
    <img src="images/one-pdf/input-pages-light.png" alt="The four pages of the sample PDF side by side. Page 1 has a heading, a list, a table with a caption and a footnote. Page 2 has a chart picture with a caption, a chart drawn as shapes and an equation. Page 3 has two columns. Page 4 is a scanned page." width="900">
  </picture>
</p>

| Page | What is on it |
|---|---|
| 1 | A title and a heading level 2, a paragraph, a list of three vendors, a table with a caption below it, a sentence with a footnote marker and a link, the footnote at the bottom, a header and a footer |
| 2 | A heading, a chart as a picture with its caption (Figure 1), the same chart drawn as shapes and text (Figure 2), a heading and an equation line |
| 3 | A heading and one block of text set in two columns |
| 4 | A scanned page: one picture of text, no text layer, no header or footer |

```bash
uv run python scripts/flow_probe.py describe examples/one-pdf/input/vendor-review.pdf examples/one-pdf/input/manifest.json
```

<!-- output: s01-input -->
```text
examples/one-pdf/input/vendor-review.pdf  (64,749 bytes, sha256 f8e1fa3efb04)
  binary file; the next step shows what is read from it
examples/one-pdf/input/manifest.json  (263 bytes, sha256 9493f8fb1e42)
  | {
  |   "documents": [
  |     {
  |       "file": "vendor-review.pdf",
  |       "key": "VENDOR-REVIEW",
  |       "title": "Vendor Review",
  |       "version": "1",
  |       "valid_from": "2026-11-01",
  |       "acl": [
  |         "group:risk",
  |         "group:procurement"
  |       ]
  |     }
  |   ]
  | ... (1 more lines)
```

The manifest is what makes this a versioned document: the id is `VENDOR-REVIEW@1`, and `valid_from` says when it starts to
apply. Stage 13 adds a second version.

**Limits.** The manifest is read as written: nothing checks that its version or valid-from date is true, and a folder is read as a whole.

### In the graph

Not applicable: the stage only reads a file and a manifest from disk, so nothing is in Neo4j yet and there is no graph to draw.

## Stage 2: scan and intake

Stage 2 of 13. **In:** The file. **Out:** Its hash, its true type and its access rules, or a review item with a reason. Previous: [Stage 1](#stage-1-the-input-pdf-and-its-content-types). Next: [Stage 3](#stage-3-parse-into-typed-elements). Flow guide: [Intake](flow/02-intake.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-scan-dark.svg">
    <img src="images/one-pdf/one-pdf-scan-light.svg" alt="Scan. The PDF is hashed, its true type is read from the bytes, it is checked against malware signatures and its access rules are copied. A file that passes goes on to parsing; a file that fails is held for review." width="900">
  </picture>
</p>

Before any reader sees the file it is hashed, its true type is read from its first bytes (the file name is not trusted),
and it is checked. The hash identifies this exact file: the same hash means "nothing changed", which stage 13 uses.

```bash
uv run python scripts/flow_probe.py intake examples/one-pdf/input/vendor-review.pdf
```

<!-- output: s02-intake -->
```text
malware scanner: none installed (local signature check only)
{"file": "vendor-review.pdf", "true_type": "pdf", "sha256": "f8e1fa3efb04", "notes": [], "stopped": null}
```

`stopped: null` means nothing held the file back. The access rules of the file (its owner and mode on this disk) are
copied beside the document, so a later stage could use them:

```bash
uv run python scripts/flow_probe.py acl examples/one-pdf/input
```

<!-- output: s02-acl -->
```text
{"id": "VENDOR-REVIEW@1", "access_rules": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"]}
```

Honest notes: no ClamAV is installed on this machine, so the malware scan is the local signature check only (the scanner
line says so), see [protection](protection.md). The access rules are enforced on every question, and this file is labeled
for the groups `risk` and `procurement`; set who is asking with `KG_USER` and `KG_GROUPS` (see [protection](protection.md)).

**Limits.** No ClamAV is installed here, so the malware scan is the local signature check; this page asks as a name and groups the caller states (the labeled stated mode); a Keycloak sign-in proves who is asking instead (`docs/sign-in.md`).

### In the graph

Not applicable: the stage checks the file before it is read, so nothing is in Neo4j yet; the access rules are stored later on the `Document` node, which the stage 4 view shows.

## Stage 3: parse into typed elements

Stage 3 of 13. **In:** The accepted PDF. **Out:** Typed elements (heading, paragraph, list, table, figure, header, footer), each with a page and a box. Previous: [Stage 2](#stage-2-scan-and-intake). Next: [Stage 4](#stage-4-chunk-and-write-the-document-graph). Flow guide: [Content extraction](flow/03-content-extraction.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-parse-dark.svg">
    <img src="images/one-pdf/one-pdf-parse-light.svg" alt="Parse. The PDF pages go through the PDF reader, which returns typed elements: headings, paragraphs, lists, tables, figures, form fields, scanned text and the header and footer, each with a page and a box." width="900">
  </picture>
</p>

The PDF reader runs a list of element extractors on every page (text, tables, pictures, scans, forms) and puts the blocks
in reading order. The inventory, by type:

```bash
uv run python scripts/flow_probe.py source examples/one-pdf/input/vendor-review.pdf
```

<!-- output: s03-source -->
```text
examples/one-pdf/input/vendor-review.pdf
  true type: pdf   reader: pdf   blocks: 27 (figure 1, footer 1, header 1, heading 6, list 1, paragraph 16, table 1)
```

27 elements. Each one has a page and a box (left, top, right, bottom, as shares of the page), so any element can be traced
back to where it sits on the page. This page and box are what a citation shows in stage 11. The next sections look at
each content type as the reader returned it.

### Headings and sections

Heading levels come from the font size against the body text. Six headings were found:

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds heading
```

<!-- output: s03-headings -->
```text
{"kind": "heading", "page": 1, "level": 1, "box": [0.05, 0.06, 0.35, 0.08], "text": "Vendor risk review", "parser": "pdf"}
{"kind": "heading", "page": 1, "level": 2, "box": [0.05, 0.12, 0.27, 0.14], "text": "1. Vendors in scope", "parser": "pdf"}
{"kind": "heading", "page": 1, "level": 2, "box": [0.05, 0.23, 0.27, 0.24], "text": "2. Spend by vendor", "parser": "pdf"}
{"kind": "heading", "page": 2, "level": 2, "box": [0.05, 0.06, 0.26, 0.07], "text": "3. Spend by region", "parser": "pdf"}
{"kind": "heading", "page": 2, "level": 2, "box": [0.05, 0.68, 0.17, 0.69], "text": "4. Scoring", "parser": "pdf"}
{"kind": "heading", "page": 3, "level": 2, "box": [0.05, 0.06, 0.33, 0.07], "text": "5. Terms in two columns", "parser": "pdf"}
```

### Paragraphs, captions and the footnote

All running text is a `paragraph`. The reader does not tell a caption or a footnote from any other paragraph, so the
caption "Table 1. ..." and the footnote text come out as paragraphs too. Page 1:

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds paragraph --page 1
```

<!-- output: s03-text -->
```text
{"kind": "paragraph", "page": 1, "box": [0.05, 0.1, 0.81, 0.11], "text": "This review covers the three vendors under the supply agreement. Spend is in USD millions.", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.36, 0.29, 0.37], "text": "Table 1. Spend and risk by vendor.", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.39, 0.95, 0.42], "text": "Orion Ltd carries the highest risk because it is a single source for sensors.¹ The notice terms are in the ...", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.89, 0.37, 0.9], "text": "¹ Orion Ltd is written Orion Limited in older contracts.", "parser": "pdf"}
```

### Lists

Lines that start with a bullet or a number become one `list` element, written back with a plain `-` for each item:

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds list
```

<!-- output: s03-list -->
```text
{"kind": "list", "page": 1, "box": [0.05, 0.15, 0.28, 0.21], "text": "- ABC Ltd supplies bearings\n- Globex supplies seals\n- Orion Ltd supplies sensors", "parser": "pdf"}
```

### Tables

A table with aligned columns becomes a `table` element that keeps its rows as data (the whole row list is in the graph,
see stage 8):

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds table
```

<!-- output: s03-table -->
```text
{"kind": "table", "page": 1, "box": [0.05, 0.26, 0.8, 0.35], "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nGlobex | US | 3.0 | Medium\nOrion Ltd | APAC | 1.2 |...", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Globex", "US", "3.0", "Medium"], ["Orion Ltd", "APAC", "1.2", "High"]], "parser": "pdf-table"}
```

### Pictures, charts and the equation (page 2)

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --page 2
```

<!-- output: s03-figure -->
```text
{"kind": "heading", "page": 2, "level": 2, "box": [0.05, 0.06, 0.26, 0.07], "text": "3. Spend by region", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.05, 0.09, 0.57, 0.1], "text": "Figure 1 shows the spend in each region. Europe is the largest.", "parser": "pdf"}
{"kind": "figure", "page": 2, "box": [0.14, 0.17, 0.62, 0.38], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
{"kind": "paragraph", "page": 2, "box": [0.05, 0.38, 0.29, 0.39], "text": "Figure 1. Spend by region (USD m).", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.05, 0.42, 0.63, 0.43], "text": "Figure 2 draws the same numbers as shapes and text, not as a picture.", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.17, 0.47, 0.19, 0.48], "text": "4.5", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.33, 0.51, 0.36, 0.52], "text": "3.0", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.16, 0.61, 0.54, 0.63], "text": "EU US APAC", "parser": "pdf"}
{"kind": "heading", "page": 2, "level": 2, "box": [0.05, 0.68, 0.17, 0.69], "text": "4. Scoring", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.05, 0.7, 0.48, 0.72], "text": "Each vendor gets a score from spend and incidents.", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.05, 0.73, 0.35, 0.74], "text": "score = 0.6 * spend + 0.4 * incidents", "parser": "pdf"}
{"kind": "paragraph", "page": 2, "box": [0.5, 0.56, 0.52, 0.57], "text": "1.2", "parser": "pdf"}
```

Read it from the top:

- Figure 1 (a chart as a picture) is a `figure` with its data points (EU 4.5, US 3.0, APAC 1.2), read by pairing the
  printed numbers with their labels. The reader says so itself in the `caption` field and asks for a check against the
  image. There is no vision model: this is a rule on printed numbers.
- "Figure 1. Spend by region (USD m)." is a plain paragraph next to the figure, not a link to it.
- Figure 2 is the same chart drawn as shapes and text. The reader sees no picture, so it is not a figure. The numbers
  come out as loose paragraphs (`4.5`, `3.0`, `EU US APAC`, and `1.2` last, out of order). Vector charts are not handled.
- The equation `score = 0.6 * spend + 0.4 * incidents` is a plain paragraph. A PDF has no equation markup the reader
  can use, so there is no `equation` element here (Word, PowerPoint, HTML and Markdown give one).

### Two columns

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --page 3
```

<!-- output: s03-columns -->
```text
{"kind": "heading", "page": 3, "level": 2, "box": [0.05, 0.06, 0.33, 0.07], "text": "5. Terms in two columns", "parser": "pdf"}
{"kind": "paragraph", "page": 3, "box": [0.05, 0.08, 0.95, 0.16], "text": "Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement....", "parser": "pdf"}
```

The reading order is right: the left column is read to its end and then the right column (stage 8 shows the full text).
The two columns end up as one paragraph, because the reader orders the lines but does not keep the column boundary.

### The scanned page

Page 4 has no text layer, only a picture of text. The reader decides per page: a page with almost no text and a picture
that covers it is a scan, and goes to OCR. On this Mac the engine is Apple Vision (Tesseract is the other engine):

```bash
uv run python scripts/flow_probe.py ocr examples/one-pdf/input/vendor-review.pdf --page 4
```

<!-- output: s03-ocr -->
```text
OCR engine (KG_OCR=auto): AppleVisionOcr
{"kind": "paragraph", "page": 4, "box": [0.09, 0.13, 0.71, 0.15], "text": "ADDENDUM 3 TO THE SUPPLY AGREEMENT", "ocr_confidence": 1.0, "parser": "picture-scan"}
{"kind": "paragraph", "page": 4, "box": [0.09, 0.18, 0.82, 0.25], "text": "Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year.", "ocr_confidence": 1.0, "parser": "picture-scan"}
```

The OCR text becomes ordinary paragraphs with a confidence. Handwriting is not verified.

### Links

The link in the sentence on page 1 is stored in the PDF as a link annotation. The reader keeps the visible words
("supply agreement") and ignores the address:

```bash
uv run python scripts/flow_probe.py links examples/one-pdf/input/vendor-review.pdf
```

<!-- output: s03-links -->
```text
{"page": 1, "uri": "https://example.com/acme-supply-agreement"}
{"page": 1, "uri": "https://example.com/acme-supply-agreement"}
```

The address is in the file (twice, because the link text wraps over two lines, so there is one rectangle for each) and
nowhere in the graph. Links are not handled.

### Header and footer

Lines that repeat at the page edge are marked `header` and `footer`. Only the first copy is kept, and it goes to the
document's metadata, not to a chunk:

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds header,footer
```

<!-- output: s03-furniture -->
```text
{"kind": "header", "page": 1, "box": [0.05, 0.04, 0.2, 0.05], "text": "ACME Vendor Review", "parser": "pdf"}
{"kind": "footer", "page": 1, "box": [0.05, 0.96, 0.19, 0.97], "text": "Confidential - Page 1", "parser": "pdf"}
```

**Limits.** Links are not handled (the address is ignored), the equation is plain text, the numbers of a vector chart come out as loose paragraphs, the two columns become one paragraph, and a table drawn only with ruled lines and no aligned text is not read.

### In the graph

Not applicable: the stage turns the file into typed elements in memory, before anything is written, so there is no graph to draw until stage 4.

## Stage 4: chunk and write the document graph

Stage 4 of 13. **In:** The typed elements. **Out:** Sections and chunks, written to Neo4j with their "where am I" lines. Previous: [Stage 3](#stage-3-parse-into-typed-elements). Next: [Stage 5](#stage-5-embed-and-index). Flow guide: [Understanding](flow/04-understanding.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-chunk-dark.svg">
    <img src="images/one-pdf/one-pdf-chunk-light.svg" alt="Chunk. Elements are grouped under their headings as sections, and sections are cut into chunks that are written to Neo4j. Each chunk carries a where-am-I line, an overlap with the one before, summaries for tables and figures, and a link to the next chunk." width="900">
  </picture>
</p>

Elements become sections (one for each heading), and sections hold chunks. A chunk is what search returns. The rules: a
table or a list is never cut in the middle, a table and a figure get a short text summary that search can find, and each
chunk starts with a "where am I" line (document, section path, page). This is the first write to Neo4j.

```bash
./run.sh docs ingest examples/one-pdf/input
```

<!-- output: s04-ingest -->
```text
documents read: 1, sent to review: 0
  VENDOR-REVIEW@1        pdf   valid 2026-11-01 to now            6 sections, 10 chunks, 2 artifacts
store: Document 1, Section 6, Chunk 10, Table 1, Figure 1, Form 0, NEXT 9
integrity: ok (4 rules)
```

`docs show` prints the document as stored, chunk by chunk:

```bash
./run.sh docs show --doc VENDOR-REVIEW@1
```

<!-- output: s04-chunks -->
```text
VENDOR-REVIEW@1  Vendor Review  (valid 2026-11-01 to now, parser pdf, sha256 f8e1fa3efb04)
  source access rules (enforced on every question): group:risk, group:procurement, fs-owner:santosh, fs-mode:-rw-r--r--
  c001 p.1 text  <Vendor Review > Vendor risk review (page 1)>
      This review covers the three vendors under the supply agreement. Spend is in USD millions.
  c002 p.1 text  <Vendor Review > Vendor risk review > 1. Vendors in scope (page 1)>
      - ABC Ltd supplies bearings - Globex supplies seals - Orion Ltd supplies sensors
  c003 p.1 table_summary  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>
      Table with 3 rows. Columns: Vendor, Region, Spend, Risk. ABC Ltd | EU | 4.5 | Low Globex | US | 3.0 | Medium O
  c004 p.1 text  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>
      Table 1. Spend and risk by vendor.  Orion Ltd carries the highest risk because it is a single source for senso
  c005 p.2 text  <Vendor Review > Vendor risk review > 3. Spend by region (page 2)>
      Figure 1 shows the spend in each region. Europe is the largest.
  c006 p.2 figure_summary  <Vendor Review > Vendor risk review > 3. Spend by region (page 2)>
      Chart read from the picture by pairing printed numbers with their labels; check against the image. Data points
  c007 p.2 text  <Vendor Review > Vendor risk review > 3. Spend by region (page 2)>
      Figure 1. Spend by region (USD m).  Figure 2 draws the same numbers as shapes and text, not as a picture.  4.5
  c008 p.2 text  <Vendor Review > Vendor risk review > 4. Scoring (page 2)>
      Each vendor gets a score from spend and incidents.  score = 0.6 * spend + 0.4 * incidents  1.2
  c009 p.3 text  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)>
      Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Co
  c010 p.4 text  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 4)>
      Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days befor
```

The chunks, by kind and where they sit:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/chunks.cypher
```

<!-- output: s04-chunk-list -->
```text
chunk, kind, page, where_am_i
"VENDOR-REVIEW@1:c001", "text", 1, "Vendor Review > Vendor risk review (page 1)"
"VENDOR-REVIEW@1:c002", "text", 1, "Vendor Review > Vendor risk review > 1. Vendors in scope (page 1)"
"VENDOR-REVIEW@1:c003", "table_summary", 1, "Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)"
"VENDOR-REVIEW@1:c004", "text", 1, "Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)"
"VENDOR-REVIEW@1:c005", "text", 2, "Vendor Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-REVIEW@1:c006", "figure_summary", 2, "Vendor Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-REVIEW@1:c007", "text", 2, "Vendor Review > Vendor risk review > 3. Spend by region (page 2)"
"VENDOR-REVIEW@1:c008", "text", 2, "Vendor Review > Vendor risk review > 4. Scoring (page 2)"
"VENDOR-REVIEW@1:c009", "text", 3, "Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)"
"VENDOR-REVIEW@1:c010", "text", 4, "Vendor Review > Vendor risk review > 5. Terms in two columns (page 4)"
```

Ten chunks. Two of them are not running text: `c003` is the summary of the table and `c006` the summary of the chart
picture (`table_summary` and `figure_summary`). Read the "where am I" lines: the scanned page (`c010`, page 4) sits
under "5. Terms in two columns", because the scan has no heading of its own and takes the section before it.

The sections, with what hangs under each:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/sections.cypher
```

<!-- output: s04-sections -->
```text
n, level, page, section, chunks, tables, figures
1, 1, 1, "Vendor risk review", 1, 0, 0
2, 2, 1, "1. Vendors in scope", 1, 0, 0
3, 2, 1, "2. Spend by vendor", 2, 1, 0
4, 2, 2, "3. Spend by region", 3, 0, 1
5, 2, 2, "4. Scoring", 1, 0, 0
6, 2, 3, "5. Terms in two columns", 2, 0, 0
```

The six sections all hang directly from the document (`HAS_SECTION`); the heading level is a property, not a nesting of
nodes. The nesting only shows in the "where am I" line.

**Limits.** Captions and footnotes are plain paragraphs, not linked to their figure, table or marker, and a figure is one node whose picture is not understood (there is no vision model).

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-lexical-dark.png">
    <img src="images/one-pdf/one-pdf-lexical-light.png" alt="Neo4j Browser graph. The blue document node leads to six gray section nodes, which lead to numbered yellow chunk nodes, a green table node and a pink figure node." width="900">
  </picture>
</p>

The document at the top, its six sections below it, and the chunks, the table and the figure on the sections they belong to. This is the map of the file, and it is what stage 4 inserted. Query `examples/one-pdf/queries/view-lexical.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-lexical.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-lexical.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-lexical -->
```text
Nodes drawn: 19
  Chunk          10
  Section         6
  Document        1
  Figure          1
  Table           1
Relationships drawn: 18
  HAS_CHUNK      10
  HAS_SECTION     6
  HAS_FIGURE      1
  HAS_TABLE       1
```


## Stage 5: embed and index

Stage 5 of 13. **In:** The chunks. **Out:** A vector and a full-text entry for each chunk. Previous: [Stage 4](#stage-4-chunk-and-write-the-document-graph). Next: [Stage 6](#stage-6-extract-entities-and-relations). Flow guide: [Knowledge stores](flow/06-knowledge-stores.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-embed-dark.svg">
    <img src="images/one-pdf/one-pdf-embed-light.svg" alt="Embed. Each chunk goes through the hashing embedder to get a 256-dimension vector. The vector index and the full-text index both sit on the Chunk node in Neo4j." width="900">
  </picture>
</p>

Every chunk is put in two indexes: a full-text index for words, and a vector index for similarity. The vectors come from a
hashing embedder, which counts words into 256 buckets. It is a stand-in that needs no model and no key, and it matches
words, not meaning. This page was captured with that offline fallback (`KG_MODELS=offline`); after `./run.sh models` a
small local embedding model (`all-MiniLM-L6-v2`, 384 dimensions) is used through the same interface. Run it after
`docs ingest`:

```bash
./run.sh docs index
```

<!-- output: s05-index -->
```text
embedded 10 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/indexes.cypher
```

<!-- output: s05-indexes -->
```text
name, type, on, state
"chunk_text", "FULLTEXT", ["Chunk"], "ONLINE"
"chunk_vec", "VECTOR", ["Chunk"], "ONLINE"
```

The vector is stored on the chunk itself, next to its text. Here are the first values of one of them:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/embedding.cypher
```

<!-- output: s05-embedding -->
```text
chunk, model, dimensions, first_values
"VENDOR-REVIEW@1:c009", "hashing-256", 256, [0.08, 0.08, -0.16, 0.0, 0.0, 0.0]
```

**Limits.** The embedder is a hashing stand-in that matches words and not meaning, so a question worded differently from the text can miss; the local embedding model of `./run.sh models` plugs in through the same port. The keyword index needs the exact word.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-embedded-dark.png">
    <img src="images/one-pdf/one-pdf-embedded-light.png" alt="Neo4j Browser graph of the ten numbered yellow chunk nodes that carry a vector. They are not joined to each other because the picture draws only the nodes that were given the vector." width="900">
  </picture>
</p>

Stage 5 adds a vector (and a keyword entry) to each chunk. It adds no node and no relationship, so the picture draws the ten chunk nodes that now carry a vector. Query `examples/one-pdf/queries/view-embedded.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-embedded.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-embedded.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-embedded -->
```text
Nodes drawn: 10
  Chunk          10
Relationships drawn: 0
```


## Stage 6: extract entities and relations

Stage 6 of 13. **In:** The chunks. **Out:** Entities and relations, each with the sentence that supports it. Previous: [Stage 5](#stage-5-embed-and-index). Next: [Stage 7](#stage-7-resolve-entities). Flow guide: [Graph building](flow/05-graph-building.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-extract-dark.svg">
    <img src="images/one-pdf/one-pdf-extract-light.svg" alt="Extract. Each chunk goes to the extractor, which uses the classes and relations of the ontology. The checker drops what the evidence does not support. What remains is stored as mentions and facts, each with its sentence and a confidence." width="900">
  </picture>
</p>

Each chunk is read by an extractor for the ontology (organizations, people, products, amounts, regulations, locations,
obligations and a few relations). The default extractor is rule based: no model, no keys, the same answer every time. Each
mention keeps the sentence it came from and a confidence. A checker drops what the evidence does not support. Then
mentions are resolved to entities (stage 7), and entities that are linked by relations form communities.

```bash
./run.sh docs graph build
```

<!-- output: s06-build -->
```text
graph run graph-f8530ba7d6 (extractor rules, cache hits 0)
entities: Amount 1, Location 2, Obligation 1, Organization 3, Person 1, Product 5, Regulation 1
mentions 21, facts 5, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: Orion Limited = Orion Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:orion-limited>organization:orion-ltd]
left out by the checker: 0
integrity: ok (4 rules)
communities: 2 built, 6 entities grouped
```

Read the middle lines: 21 mentions became 15 entities (several mentions point to one entity), five facts were found, and
one merge happened: `Orion Limited = Orion Ltd`. Stage 7 shows where that came from.

The entities, read from Neo4j:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/entities.cypher
```

<!-- output: s06-entities -->
```text
type, name, mentions, merged_into
"Amount", "USD 10,000", 1, ""
"Location", "EU", 1, ""
"Location", "Rotterdam site", 1, ""
"Obligation", "90 days written notice", 1, ""
"Organization", "ABC Ltd", 3, ""
"Organization", "Globex", 2, ""
"Organization", "Orion Limited", 1, "organization:orion-ltd"
"Organization", "Orion Ltd", 5, ""
"Person", "Santosh Shinde", 1, ""
"Product", "Sensor-Y", 1, ""
"Product", "Widget-X", 1, ""
"Product", "bearings", 1, ""
"Product", "seals", 1, ""
"Product", "sensors", 1, ""
"Regulation", "GDPR", 1, ""
```

and the relations between them:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/relations.cypher
```

<!-- output: s06-relations -->
```text
relation, source, target, confidence
"SAME_AS", "Orion Limited", "Orion Ltd", 1.0
"SUPPLIES", "ABC Ltd", "Widget-X", 0.9
"SUPPLIES", "ABC Ltd", "bearings", 0.6
"SUPPLIES", "Globex", "seals", 0.6
"SUPPLIES", "Orion Ltd", "Sensor-Y", 0.9
"SUPPLIES", "Orion Ltd", "sensors", 0.6
```

The confidence of a relation shows how it was found: 0.9 for "X supplies Widget-X" (a named product) and 0.6 for "X
supplies bearings" (a plain noun). The risk and spend values of the table (Low, Medium, High, 4.5) are not entities: the
ontology has no class for them. The extractor is rule based and offline, so it finds what its rules describe (companies
with a legal suffix, "X supplies Y", amounts, a few regulations, notice periods "N days written notice") and misses the
rest. Stage 12 shows one such miss.

**Limits.** The extractor is rule based and offline: it finds what its rules describe and misses the rest, as the scanned page shows. A model-based extractor can replace it through the same interface; none is bundled.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-entities-in-chunks-dark.png">
    <img src="images/one-pdf/one-pdf-entities-in-chunks-light.png" alt="Neo4j Browser graph. The blue document node leads to gray sections, then to numbered yellow chunks, then to small gray mention nodes, which resolve to purple entity nodes such as Orion Ltd, ABC Ltd, Widget-X, Santosh Shinde, GDPR and USD 10,000." width="900">
  </picture>
</p>

The path from the document to each entity it mentions, through the section, the chunk and the mention. Reading it from an entity back to the document is how a fact is traced to its page. Only four chunks have entities (`c002`, `c003`, `c004` and `c009`), so only they appear. Query `examples/one-pdf/queries/view-entities-in-chunks.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-entities-in-chunks.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-entities-in-chunks.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-entities-in-chunks -->
```text
Nodes drawn: 44
  Mention        21
  Entity         15
  Chunk           4
  Section         3
  Document        1
Relationships drawn: 49
  HAS_MENTION    21
  RESOLVES_TO    21
  HAS_CHUNK       4
  HAS_SECTION     3
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-entity-network-dark.png">
    <img src="images/one-pdf/one-pdf-entity-network-light.png" alt="Neo4j Browser graph of purple entity nodes. Orion Limited points to Orion Ltd, which supplies Sensor-Y and sensors. ABC Ltd supplies bearings and Widget-X. Globex supplies seals." width="900">
  </picture>
</p>

Only the entities and the relations between them: three suppliers with what they supply, and the merge of `Orion Limited` into `Orion Ltd` (`SAME_AS`). Query `examples/one-pdf/queries/view-entity-network.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-entity-network.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-entity-network.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-entity-network -->
```text
Nodes drawn: 9
  Entity          9
Relationships drawn: 6
  SUPPLIES        5
  SAME_AS         1
```


## Stage 7: resolve entities

Stage 7 of 13. **In:** The extracted entities. **Out:** Merged entities, links that can be undone, and a review queue. Previous: [Stage 6](#stage-6-extract-entities-and-relations). Next: [Stage 8](#stage-8-load-and-schema-in-neo4j). Flow guide: [Graph building](flow/05-graph-building.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-resolve-dark.svg">
    <img src="images/one-pdf/one-pdf-resolve-light.svg" alt="Resolve. A mention in the text and a name in a footnote go through five layers: exact name, strong id, candidate pairs, a judge and a review queue. A match becomes a SAME_AS link to one canonical entity, which can join a community." width="900">
  </picture>
</p>

The footnote on page 1 says "Orion Ltd is written Orion Limited in older contracts". The two names are one company. Names
are resolved in layers (a strong id, the normalized name, a judge, and a review queue for what is unsure). Here the judge
merged them. Nothing is deleted: `Orion Limited` stays as an entity, points to the canonical one, and a `SAME_AS` link
records the layer, the reason and the confidence, so a merge can be undone.

```bash
./run.sh docs graph show --name "Orion Limited"
```

<!-- output: s07-entity -->
```text
Orion Ltd  [Organization]  organization:orion-ltd
  also written as: Orion Limited
  5 mentions, confidence 0.90
  -[SUPPLIES]-> sensors  (0.60, c002 of VENDOR-REVIEW@1)  "- Orion Ltd supplies sensors"
  -[SUPPLIES]-> Sensor-Y  (0.90, c009 of VENDOR-REVIEW@1)  "Orion Ltd supplies Sensor-Y for the Rotterdam site"
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/same-as.cypher
```

<!-- output: s07-sameas -->
```text
merged, into, layer, confidence, method, status, decided_by
"Orion Limited", "Orion Ltd", 4, 1.0, "judge: same name apart from the legal suffix", "active", "judge"
```

The review queue is where an unsure pair waits for a person. Nothing is waiting here:

```bash
./run.sh docs graph review
```

<!-- output: s07-review -->
```text
waiting for review: 0
```

Entities that are linked by relations form communities, which are used to answer questions about the whole collection:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/communities.cypher
```

<!-- output: s07-communities -->
```text
community, title, entities
"C001", "ABC Ltd / Widget-X / bearings", 3
"C002", "Orion Ltd / Sensor-Y / sensors", 3
```

Each community is one supplier with the named product and the plain-noun product it supplies. `Globex` and `seals` are a
pair of two, which is too small to form a community, so the two groups hold six of the entities.

**Limits.** The judge is rule based, a pair it cannot decide goes to a review queue (empty here), and one PDF has no cross-document links to merge.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-same-as-dark.png">
    <img src="images/one-pdf/one-pdf-same-as-light.png" alt="Neo4j Browser graph. Five gray mention nodes point with RESOLVES_TO to two purple entity nodes, Orion Ltd and Orion Limited, which are joined by SAME_AS." width="900">
  </picture>
</p>

The mentions that were merged: five mentions resolve to two entities, joined by a `SAME_AS` link that can be undone. Query `examples/one-pdf/queries/view-same-as.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-same-as.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-same-as.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-same-as -->
```text
Nodes drawn: 7
  Mention         5
  Entity          2
Relationships drawn: 6
  RESOLVES_TO     5
  SAME_AS         1
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-communities-dark.png">
    <img src="images/one-pdf/one-pdf-communities-light.png" alt="Neo4j Browser graph. Two red community nodes. Orion Ltd, Sensor-Y and sensors belong to one, and ABC Ltd, Widget-X and bearings to the other." width="900">
  </picture>
</p>

Each entity points to its community with `IN_COMMUNITY`. Each community is one supplier with the named product and the plain-noun product it supplies. Query `examples/one-pdf/queries/view-communities.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-communities.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-communities.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-communities -->
```text
Nodes drawn: 8
  Entity          6
  Community       2
Relationships drawn: 6
  IN_COMMUNITY    6
```


## Stage 8: load and schema in Neo4j

Stage 8 of 13. **In:** Everything the three commands above wrote. **Out:** The schema, constraints, indexes and counts in Neo4j, and where each content type ended up. Previous: [Stage 7](#stage-7-resolve-entities). Next: [Stage 9](#stage-9-present-and-visualize-the-graph). Flow guide: [Knowledge stores](flow/06-knowledge-stores.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-load-dark.svg">
    <img src="images/one-pdf/one-pdf-load-light.svg" alt="Load. Two writes, the document graph from ingest and the entity graph from the graph build, fill Neo4j. The database holds constraints, indexes, nodes, relationships and properties, and integrity rules check the result." width="900">
  </picture>
</p>

Two commands wrote to Neo4j: `docs ingest` wrote the document graph (document, sections, chunks, the table and the
figure) and `docs graph build` wrote the entity graph (mentions, entities, communities, and a `GraphRun` node that records
the build). Every document-layer node has a unique id, enforced by a constraint:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/schema-constraints.cypher
```

<!-- output: s08-constraints -->
```text
name, type, on, properties
"chunk_id", "NODE_PROPERTY_UNIQUENESS", ["Chunk"], ["id"]
"community_id", "NODE_PROPERTY_UNIQUENESS", ["Community"], ["id"]
"doc_id", "NODE_PROPERTY_UNIQUENESS", ["Document"], ["id"]
"entity_id", "NODE_PROPERTY_UNIQUENESS", ["Entity"], ["id"]
"figure_id", "NODE_PROPERTY_UNIQUENESS", ["Figure"], ["id"]
"form_id", "NODE_PROPERTY_UNIQUENESS", ["Form"], ["id"]
"mention_id", "NODE_PROPERTY_UNIQUENESS", ["Mention"], ["id"]
"section_id", "NODE_PROPERTY_UNIQUENESS", ["Section"], ["id"]
"table_id", "NODE_PROPERTY_UNIQUENESS", ["Table"], ["id"]
```

The indexes, with the full-text and vector indexes among the range indexes that make lookups by id fast:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/schema-indexes.cypher
```

<!-- output: s08-indexes -->
```text
name, type, on, properties, state
"chunk_doc", "RANGE", ["Chunk"], ["doc_id"], "ONLINE"
"chunk_id", "RANGE", ["Chunk"], ["id"], "ONLINE"
"chunk_text", "FULLTEXT", ["Chunk"], ["text", "context_line"], "ONLINE"
"chunk_vec", "VECTOR", ["Chunk"], ["embedding", "doc_id"], "ONLINE"
"community_id", "RANGE", ["Community"], ["id"], "ONLINE"
"doc_id", "RANGE", ["Document"], ["id"], "ONLINE"
"document_key", "RANGE", ["Document"], ["key"], "ONLINE"
"entity_id", "RANGE", ["Entity"], ["id"], "ONLINE"
"entity_names", "FULLTEXT", ["Entity"], ["name", "aliases"], "ONLINE"
"figure_id", "RANGE", ["Figure"], ["id"], "ONLINE"
"form_id", "RANGE", ["Form"], ["id"], "ONLINE"
"mention_chunk", "RANGE", ["Mention"], ["chunk_id"], "ONLINE"
"mention_entity", "RANGE", ["Mention"], ["entity_id"], "ONLINE"
"mention_id", "RANGE", ["Mention"], ["id"], "ONLINE"
"section_id", "RANGE", ["Section"], ["id"], "ONLINE"
"table_id", "RANGE", ["Table"], ["id"], "ONLINE"
```

The properties each node label carries (the vector is the `embedding` of a chunk):

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/schema-properties.cypher
```

<!-- output: s08-properties -->
```text
label, properties
"Chunk", ["id", "kind", "text", "doc_id", "context_line", "quality", "embedding", "hidden", "embedding_model", "page", "order", "box"]
"Community", ["id", "title", "built_at", "size", "summary", "doc_ids"]
"Document", ["id", "key", "title", "path", "parser", "valid_from", "metadata_json", "type", "version", "sha256"]
"Entity", ["id", "name", "ids_json", "low_confidence", "merged_into", "confidence", "mention_count", "type", "clean_names", "aliases"]
"Figure", ["id", "doc_id", "quality", "data_json", "summary", "page", "box"]
"Mention", ["id", "name", "doc_id", "type", "chunk_id", "entity_id", "run_id", "ids_json", "low_confidence", "confidence", "extractor", "sentence"]
"Section", ["id", "doc_id", "title", "page_start", "order", "level"]
"Table", ["id", "doc_id", "data_json", "page", "box", "summary"]
```

What the database holds for this one PDF:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/counts.cypher
```

<!-- output: s08-counts -->
```text
label, nodes
"Chunk", 10
"Community", 2
"Document", 1
"Entity", 15
"Figure", 1
"GraphRun", 1
"Mention", 21
"Section", 6
"Table", 1
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/relationships.cypher
```

<!-- output: s08-relationships -->
```text
from_label, relationship, to_label, relationships
"Chunk", "HAS_MENTION", "Mention", 21
"Chunk", "NEXT", "Chunk", 9
"Chunk", "SUMMARIZES", "Figure", 1
"Chunk", "SUMMARIZES", "Table", 1
"Document", "HAS_SECTION", "Section", 6
"Entity", "IN_COMMUNITY", "Community", 6
"Entity", "SAME_AS", "Entity", 1
"Entity", "SUPPLIES", "Entity", 5
"Mention", "RESOLVES_TO", "Entity", 21
"Section", "HAS_CHUNK", "Chunk", 10
"Section", "HAS_FIGURE", "Figure", 1
"Section", "HAS_TABLE", "Table", 1
```

The shape, in one line each:

- `Document` has six `Section` nodes (`HAS_SECTION`). A `Section` has its `Chunk` nodes (`HAS_CHUNK`), its `Table` and its
  `Figure` (`HAS_TABLE`, `HAS_FIGURE`). Chunks are chained in reading order (`NEXT`).
- A chunk that summarizes a table or a figure points to it (`SUMMARIZES`).
- A chunk holds `Mention` nodes (`HAS_MENTION`). Each mention points to the `Entity` it was resolved to (`RESOLVES_TO`),
  so every entity is traceable to a chunk, a page and a box.
- Entities are joined by `SUPPLIES` and `SAME_AS`, and each grouped entity belongs to a `Community` (`IN_COMMUNITY`).

The picture of this schema, drawn from the live database, is under "In the graph" at the end of this stage.

The document node, with the hash that identifies this exact file:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/document.cypher
```

<!-- output: s08-document -->
```text
id, type, parser, valid_from, sha256, path
"VENDOR-REVIEW@1", "pdf", "pdf", "2026-11-01", "f8e1fa3efb04", "examples/one-pdf/input/vendor-review.pdf"
```

Neo4j Community cannot enforce "must have" constraints, so the rules that Enterprise would enforce run as a check after
every write. Four rules for the document layer (every chunk has a page, a section and a context line; every section
belongs to a document; every table, figure and form has a page and a summary chunk; chunks are linked by `NEXT` in
reading order) and four for the entity graph (every mention points at an existing chunk and entity; every entity has a
mention; every fact has an evidence chunk, a sentence and a confidence; every `SAME_AS` joins two existing entities). A
broken rule prints the problem and fails the command:

```bash
./run.sh docs check
```

<!-- output: s08-check -->
```text
integrity: ok
```

```bash
./run.sh docs graph check
```

<!-- output: s08-graph-check -->
```text
graph integrity: ok
```

### Where each content type ended up

For each content type: where it is in the PDF, the element the reader made, the chunk it ended up in, the entities taken
from it, and the graph nodes and edges. The Cypher results below are read from the live graph.

| Content type | In the PDF | Parsed as | Chunk | Entities and graph |
|---|---|---|---|---|
| Heading and section | Page 1, "1. Vendors in scope" | `heading` level 2 | none (it is the section title) | a `Section` node joined to `Document` by `HAS_SECTION` |
| Paragraph | Page 1, first sentence | `paragraph` | `c001` | none: no entity matched |
| List | Page 1, three vendors | `list` | `c002` | `ABC Ltd`, `Globex`, `Orion Ltd`, three products, three `SUPPLIES` edges |
| Table | Page 1, "2. Spend by vendor" | `table` with rows | `c003` (summary) | a `Table` node, three organizations |
| Figure (picture) | Page 2, Figure 1 | `figure` with points | `c006` (summary) | a `Figure` node with the data points |
| Caption | Page 2, "Figure 1. ..." | `paragraph` | `c007` | not linked to the figure; no entity |
| Footnote | Page 1, bottom | `paragraph` | `c004` | `Orion Limited` merged into `Orion Ltd` by `SAME_AS` |
| Link | Page 1, "supply agreement" | not read | none | nothing |
| Two columns | Page 3 | `paragraph` (both columns) | `c009` | ten entities |
| Scanned page | Page 4 | OCR `paragraph` | `c010` | no entity |
| Equation | Page 2, "score = ..." | `paragraph` | `c008` | none |
| Vector chart | Page 2, Figure 2 | loose `paragraph` elements | `c007`, `c008` | none |

The heading and section are shown in stage 4: the heading is a `Section` node, and the "where am I" line of every chunk
below it carries the heading path.

#### Paragraph

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-paragraph.cypher
```

<!-- output: s08-trace-paragraph -->
```text
section, chunk, page, box, text
"Vendor risk review", "VENDOR-REVIEW@1:c001", 1, [0.0524, 0.0952, 0.8072, 0.1083], "This review covers the three vendors under the supply agreement. Spend is in USD millions."
```

The `box` is the place on page 1 (left, top, right, bottom as shares of the page). No entity was found: the sentence names
no organization, product, amount or person.

#### List

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-list.cypher
```

<!-- output: s08-trace-list -->
```text
chunk, type, entity, relation, target
"VENDOR-REVIEW@1:c002", "Organization", "ABC Ltd", "SUPPLIES", "Widget-X"
"VENDOR-REVIEW@1:c002", "Organization", "ABC Ltd", "SUPPLIES", "bearings"
"VENDOR-REVIEW@1:c002", "Organization", "Globex", "SUPPLIES", "seals"
"VENDOR-REVIEW@1:c002", "Organization", "Orion Ltd", "SUPPLIES", "Sensor-Y"
"VENDOR-REVIEW@1:c002", "Organization", "Orion Ltd", "SUPPLIES", "sensors"
"VENDOR-REVIEW@1:c002", "Product", "bearings", NULL, NULL
"VENDOR-REVIEW@1:c002", "Product", "seals", NULL, NULL
"VENDOR-REVIEW@1:c002", "Product", "sensors", NULL, NULL
```

Each list item is a sentence "X supplies Y": three suppliers, three products and three `SUPPLIES` edges from this chunk.
The query follows every `SUPPLIES` edge of these entities, so it also shows `ABC Ltd` to `Widget-X` and `Orion Ltd` to
`Sensor-Y`, which come from page 3. A name seen in two places (`Globex` is in the list and in the table) is one entity with
two mentions.

#### Table

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-table.cypher
```

<!-- output: s08-trace-table -->
```text
section, table, page, box, summary_chunk, entities, rows
"2. Spend by vendor", "VENDOR-REVIEW@1:a1", 1, [0.0524, 0.2564, 0.7967, 0.3479], "VENDOR-REVIEW@1:c003", ["Globex", "ABC Ltd", "Orion Ltd"], "{\"rows\": [[\"Vendor\", \"Region\", \"Spend\", \"Risk\"], [\"ABC Ltd\", \"EU\", \"4.5\", \"Low\"], [\"Globex\", \"US\", \"3.0\", \"Medium\"], [\"Orion Ltd\", \"APAC\", \"1.2\", \"High\"]]}"
```

The `Table` node keeps the rows as data (`rows`), and the summary chunk `c003` carries them as text for search. The three
organizations in the table are the same entities as in the list.

#### Figure and caption

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-figure.cypher
```

<!-- output: s08-trace-figure -->
```text
section, figure, page, box, quality, data, summary_chunk
"3. Spend by region", "VENDOR-REVIEW@1:a2", 2, [0.1429, 0.1683, 0.619, 0.3788], 1.0, "{\"caption\": \"Chart read from the picture by pairing printed numbers with their labels; check against the image.\", \"points\": [[\"EU\", 4.5], [\"US\", 3.0], [\"APAC\", 1.2]]}", "VENDOR-REVIEW@1:c006"
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-caption.cypher
```

<!-- output: s08-trace-caption -->
```text
chunk, page, text, mentions
"VENDOR-REVIEW@1:c007", 2, "Figure 1. Spend by region (USD m).

Figure 2 draws the same numbers as shapes and text, not as a picture.

4.5

3.0

EU US APAC", 0
```

The `Figure` node holds the chart numbers and the confidence of the reading. The caption chunk `c007` is a separate chunk
under the same section: it holds "Figure 1. ..." and also the loose text of the vector chart, which is why a vector chart
is a limit and not a feature.

#### Footnote

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-footnote-text.cypher
```

<!-- output: s08-trace-footnote-text -->
```text
chunk, page, text
"VENDOR-REVIEW@1:c004", 1, "Table 1. Spend and risk by vendor.

Orion Ltd carries the highest risk because it is a single source for sensors.¹ The notice terms are in the supply agreement

¹ Orion Ltd is written Orion Limited in older contracts."
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-footnote.cypher
```

<!-- output: s08-trace-footnote -->
```text
mention, entity, merged_into, same_as, layer, confidence
"Orion Limited", "Orion Limited", "organization:orion-ltd", "Orion Ltd", 4, 1.0
"Orion Ltd", "Orion Ltd", "", NULL, NULL, NULL
```

The footnote is not a node of its own. It was read as a paragraph at the bottom of page 1 and joined the chunk of the
text above it, with the marker `¹` still in the text. It is still useful: it says "Orion Ltd is written Orion Limited in
older contracts", so the mention `Orion Limited` was found, and entity resolution merged it into `Orion Ltd` (layer 4,
confidence 1.0).

#### Two columns

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-columns-text.cypher
```

<!-- output: s08-trace-columns-text -->
```text
text
"Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: Santosh Shinde. Deliveries arrive on Tuesday and Friday. Damaged goods are reported within five days. Spare sensors are held at the site. ABC Ltd supplies Widget-X in the EU region. Either party may end the agreement with 90 days written notice. Personal data is handled under GDPR. Prices are fixed for one year. Invoices are paid within thirty days. Disputes go to the buyer first."
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-columns.cypher
```

<!-- output: s08-trace-columns -->
```text
chunk, page, type, entity
"VENDOR-REVIEW@1:c009", 3, "Amount", "USD 10,000"
"VENDOR-REVIEW@1:c009", 3, "Location", "EU"
"VENDOR-REVIEW@1:c009", 3, "Location", "Rotterdam site"
"VENDOR-REVIEW@1:c009", 3, "Obligation", "90 days written notice"
"VENDOR-REVIEW@1:c009", 3, "Organization", "ABC Ltd"
"VENDOR-REVIEW@1:c009", 3, "Organization", "Orion Ltd"
"VENDOR-REVIEW@1:c009", 3, "Person", "Santosh Shinde"
"VENDOR-REVIEW@1:c009", 3, "Product", "Sensor-Y"
"VENDOR-REVIEW@1:c009", 3, "Product", "Widget-X"
"VENDOR-REVIEW@1:c009", 3, "Regulation", "GDPR"
```

The left column comes first and the right column second, so "ABC Ltd supplies Widget-X in the EU region" is read as one
sentence, not mixed with the left column. That is why `ABC Ltd` is linked to `Widget-X` and not to `Sensor-Y`. All ten
entities of the page (a person, a regulation, an amount, two locations, an obligation, two organizations, two products)
come from this one chunk. `Rotterdam site` is stored as the location, including the word `site`, because the rule that
finds it matches "for the X site".

#### The scanned page

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-scan.cypher
```

<!-- output: s08-trace-scan -->
```text
chunk, page, text, mentions
"VENDOR-REVIEW@1:c010", 4, "Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year.", 0
```

The OCR text is in the graph and is searchable (stage 10), but it produced no entity: the rule for obligations looks for
"N days written notice", and the scan says "90 days before expiry". The first line of the chunk, "Disputes go to the buyer
first.", is the end of page 3's text carried over as a one-sentence overlap.

#### Equation

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-equation.cypher
```

<!-- output: s08-trace-equation -->
```text
chunk, page, text, mentions
"VENDOR-REVIEW@1:c008", 2, "Each vendor gets a score from spend and incidents.

score = 0.6 * spend + 0.4 * incidents

1.2", 0
```

The equation is searchable text and nothing more. The stray `1.2` at the end is the last number of the vector chart
(Figure 2), which the reader ordered after the equation.

**Limits.** Deleting every document leaves the `GraphRun` record of the last build, and one PDF has no cross-document links.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-schema-dark.png">
    <img src="images/one-pdf/one-pdf-schema-light.png" alt="Neo4j Browser schema graph with one node for each label: Document, Section, Chunk, Table, Figure, Mention, Entity, Community and GraphRun, joined by arrows for the relationship types. GraphRun has no arrow to the others." width="900">
  </picture>
</p>

The schema drawn from the live database with `CALL db.schema.visualization()`: one node for each label and one arrow for each relationship type. The small `GraphRun` node has no relationship to the others. Query `examples/one-pdf/queries/view-schema.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-schema.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-schema.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-schema -->
```text
Nodes drawn: 9
  Chunk           1
  Community       1
  Document        1
  Entity          1
  Figure          1
  GraphRun        1
  Mention         1
  Section         1
  Table           1
Relationships drawn: 12
  SUMMARIZES      2
  HAS_CHUNK       1
  HAS_FIGURE      1
  HAS_MENTION     1
  HAS_SECTION     1
  HAS_TABLE       1
  IN_COMMUNITY    1
  NEXT            1
  RESOLVES_TO     1
  SAME_AS         1
  SUPPLIES        1
```


## Stage 9: present and visualize the graph

Stage 9 of 13. **In:** The graph in Neo4j. **Out:** Pictures of it in Neo4j Browser, each with the Cypher that makes it. Previous: [Stage 8](#stage-8-load-and-schema-in-neo4j). Next: [Stage 10](#stage-10-retrieve). Flow guide: [Knowledge stores](flow/06-knowledge-stores.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-present-dark.svg">
    <img src="images/one-pdf/one-pdf-present-light.svg" alt="Present. Neo4j Browser reads the database and draws six views, each from one Cypher query: the document map, the entities in their chunks, the entity network, the communities, the schema and the citation path." width="900">
  </picture>
</p>

The graph is in Neo4j, and Neo4j Browser is the viewer. Every picture on this page is a screenshot of the real Browser, drawn
from the query named beside it, and `scripts/capture_one_pdf_browser.py` takes them from the live database. The stages
above and below each show the part of the graph they insert or read; this stage shows all of it, and how to open every
view yourself.

### Open the views yourself

1. Start Neo4j with `./run.sh up`, then load the sample: `./run.sh docs ingest examples/one-pdf/input`,
   `./run.sh docs index` and `./run.sh docs graph build`.
2. Open <http://localhost:17474> and connect to `bolt://localhost:17687` (user `neo4j`, password `kgpoc-local-only`; the
   password is for this local container only).
3. Load the style so the colors match the pictures: type `:style` and press run, click the upload icon at the top right of
   the frame, choose `examples/neo4j-browser/documents.grass` (or `documents-schema.grass` for the schema) and click Import in the
   preview. It sets the color and the size of every label. `scripts/browser_style.py` writes both files.
4. Paste a query from the table below and press run (Ctrl+Enter or Cmd+Enter).
5. To show a name on a node, click the label in the overview panel under the graph and pick the caption property: `title`
   for a document, section and community, `order` for a chunk, `name` for a mention and an entity.
6. For a tree such as the document map, open the layout menu at the top right of the graph and choose Hierarchical layout;
   for a network leave the force layout and wait until it stops moving. Then press Zoom to fit.
7. Neo4j Browser follows the system theme, so the same query looks like the light or the dark pictures on this page.

The colors are the same in every picture of this page, the flow guides and the [views guide](graph-views.md):

| Label | Color | Caption |
|---|---|---|
| `Document` | blue | title and version |
| `Section` | gray | title |
| `Chunk` | yellow | order |
| `Table` and `Figure` | green and pink | their label |
| `Mention` | light gray | the words in the text |
| `Entity` | purple | name |
| `Community` | red | title |
| `GraphRun` | pale blue | id |

### All the views

| View | What it shows | Query | Shown in |
|---|---|---|---|
| `one-pdf-whole-graph` | Everything inserted: document, sections, chunks, table, figure, mentions, entities, facts, communities | `view-whole-graph.cypher` | [Stage 9](#stage-9-present-and-visualize-the-graph) |
| `one-pdf-embedded` | The chunks that carry a vector | `view-embedded.cypher` | [Stage 5](#stage-5-embed-and-index) |
| `one-pdf-lexical` | Document, sections, chunks, table and figure | `view-lexical.cypher` | [Stage 4](#stage-4-chunk-and-write-the-document-graph) |
| `one-pdf-entities-in-chunks` | Document down to the entities, through section, chunk and mention | `view-entities-in-chunks.cypher` | [Stage 6](#stage-6-extract-entities-and-relations) |
| `one-pdf-entity-network` | Entities and the facts between them | `view-entity-network.cypher` | [Stage 6](#stage-6-extract-entities-and-relations) |
| `one-pdf-same-as` | Mentions merged into one entity by `SAME_AS` | `view-same-as.cypher` | [Stage 7](#stage-7-resolve-entities) |
| `one-pdf-communities` | Entities and their communities | `view-communities.cypher` | [Stage 7](#stage-7-resolve-entities) |
| `one-pdf-schema` | The schema, one node for each label | `view-schema.cypher` | [Stage 8](#stage-8-load-and-schema-in-neo4j) |
| `one-pdf-keyword` | Chunks the keyword search ranks highest | `view-keyword.cypher` | [Stage 10](#stage-10-retrieve) |
| `one-pdf-vector` | Chunks nearest to one chunk by vector | `view-vector.cypher` | [Stage 10](#stage-10-retrieve) |
| `one-pdf-expansion` | The walk from an entity over `SUPPLIES` and `SAME_AS` | `view-expansion.cypher` | [Stage 10](#stage-10-retrieve) |
| `one-pdf-citation-path` | The citation followed back to the PDF | `view-citation-path.cypher` | [Stage 11](#stage-11-answer-with-citations) |
| `one-pdf-versions-two` | Both versions after the update | `view-versions.cypher` | [Stage 13](#stage-13-re-run-update-and-remove) |
| `one-pdf-versions-one` | Version 1 alone after version 2 is deleted | `view-versions.cypher` | [Stage 13](#stage-13-re-run-update-and-remove) |

### Tables and raw rows

Every Browser result also has a Table tab and a Raw tab for the same query, and `cypher-shell` prints the same rows in a
terminal, which is how the outputs on this page were captured.

**Limits.** Colors, captions and sizes in Neo4j Browser come from a style file and are not stored in the database; the Browser draws what a query returns, so a large graph needs a narrower query.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-whole-graph-dark.png">
    <img src="images/one-pdf/one-pdf-whole-graph-light.png" alt="Neo4j Browser graph of everything the one PDF put in the database. A blue document node leads to gray section nodes, then to yellow chunk nodes, a green table node and a pink figure node. Chunks lead to small gray mention nodes, which resolve to purple entity nodes such as Orion Ltd, ABC Ltd and Sensor-Y, and two red community nodes gather the entities." width="900">
  </picture>
</p>

Everything the one PDF inserted, in one picture: the document, its sections, chunks, table and figure, the mentions, the entities, the facts between them and the communities. The facts are the arrows between entities (`SUPPLIES`, `SAME_AS`), not a node of their own. Query `examples/one-pdf/queries/view-whole-graph.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-whole-graph.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-whole-graph.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-whole-graph -->
```text
Nodes drawn: 57
  Mention        21
  Entity         15
  Chunk          10
  Section         6
  Community       2
  Document        1
  Figure          1
  Table           1
Relationships drawn: 72
  HAS_MENTION    21
  RESOLVES_TO    21
  HAS_CHUNK      10
  HAS_SECTION     6
  IN_COMMUNITY    6
  SUPPLIES        5
  HAS_FIGURE      1
  HAS_TABLE       1
  SAME_AS         1
```


## Stage 10: retrieve

Stage 10 of 13. **In:** A query. **Out:** Ranked chunks (keyword, vector, hybrid, re-ranked) and the neighbors found by a walk over the graph. Previous: [Stage 9](#stage-9-present-and-visualize-the-graph). Next: [Stage 11](#stage-11-answer-with-citations). Flow guide: [Use and operate](flow/07-use-and-operate.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-retrieve-dark.svg">
    <img src="images/one-pdf/one-pdf-retrieve-light.svg" alt="Retrieve. A question goes to keyword search, vector search and a walk over the entity graph. Rank fusion merges the lists, a re-ranker orders them, and the evidence comes back with its page and box." width="900">
  </picture>
</p>

`docs search` has four modes. `keyword` is the full-text index, `vector` is similarity on the chunk vectors, `hybrid`
joins the two lists with reciprocal-rank fusion, and `rerank` (the default) re-orders the fused list with a rule-based
re-ranker. The graph walk is a fifth route that stage 11 uses. The query below is one a person would type:
"approval limit for orders". The PDF says "Orders above USD 10,000 need approval from Procurement" on page 3.

### Keyword

The words are looked up in the full-text index (the straight Cypher call first, then the same through the tool):

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/keyword.cypher
```

<!-- output: s10-keyword -->
```text
chunk, score, text
"VENDOR-REVIEW@1:c010", 0.71, "Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT

Re"
"VENDOR-REVIEW@1:c004", 0.45, "Table 1. Spend and risk by vendor.

Orion Ltd carries the highest risk"
"VENDOR-REVIEW@1:c009", 0.28, "Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 1"
```

```bash
./run.sh docs search "approval limit for orders" --mode keyword --limit 3
```

<!-- output: s10-search-keyword -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'approval limit for orders' (keyword)
1. VENDOR-REVIEW@1 p.3  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)>  score 1.4444
   Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: San
2. VENDOR-REVIEW@1 p.4  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 4)>  score 0.5107
   Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. 
3. VENDOR-REVIEW@1 p.1  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>  score 0.4518
   Table 1. Spend and risk by vendor.  Orion Ltd carries the highest risk because it is a single source for sensors.¹ The n
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-keyword-table-dark.png">
    <img src="images/one-pdf/one-pdf-keyword-table-light.png" alt="Neo4j Browser table of the keyword search for the word notice. Three rows: chunk c010 with score 0.71, chunk c004 with 0.45 and chunk c009 with 0.28, each with the first words of its text." width="900">
  </picture>
</p>

Queries `examples/one-pdf/queries/keyword.cypher` (the table) and `examples/one-pdf/queries/view-keyword.cypher` (the
graph, drawn under "In the graph" at the end of this stage): the hits are chunks, and the graph shows where in the document each one sits.

### Vector

The vector index finds chunks whose word counts are close to the question. Neo4j cannot embed a sentence by itself, so the
Cypher below uses the stored vector of chunk `c010` as the probe and shows its four nearest chunks:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/retrieval-vector.cypher
```

<!-- output: s10-vector -->
```text
chunk, page, score, text
"VENDOR-REVIEW@1:c010", 4, 1.0, "Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGR"
"VENDOR-REVIEW@1:c009", 3, 0.724, "Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders a"
"VENDOR-REVIEW@1:c001", 1, 0.671, "This review covers the three vendors under the supply agreem"
"VENDOR-REVIEW@1:c008", 2, 0.664, "Each vendor gets a score from spend and incidents.

score = "
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-vector-table-dark.png">
    <img src="images/one-pdf/one-pdf-vector-table-light.png" alt="Neo4j Browser table of the four chunks nearest to chunk c010 by vector. Chunk c010 is first with score 1.0, then c009 with 0.723, c001 with 0.671 and c008 with 0.664, each with page and the first words of its text." width="900">
  </picture>
</p>

Queries `examples/one-pdf/queries/retrieval-vector.cypher` (the table) and `examples/one-pdf/queries/view-vector.cypher`
(the graph, drawn under "In the graph" at the end of this stage). With the question itself, through the tool:

```bash
./run.sh docs search "approval limit for orders" --mode vector --limit 3
```

<!-- output: s10-search-vector -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'approval limit for orders' (vector)
1. VENDOR-REVIEW@1 p.1  <Vendor Review > Vendor risk review (page 1)>  score 0.5326
   This review covers the three vendors under the supply agreement. Spend is in USD millions.
2. VENDOR-REVIEW@1 p.1  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>  score 0.5202
   Table 1. Spend and risk by vendor.  Orion Ltd carries the highest risk because it is a single source for sensors.¹ The n
3. VENDOR-REVIEW@1 p.3  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)>  score 0.5178
   Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: San
```

### Hybrid and re-rank

Hybrid keeps both lists and fuses them by rank, and each result says which list found it and at which rank. The third hit
shows why this helps: the vector search ranked chunk `c010` tenth for this question and the keyword search second, so
neither list alone would have put it in the top three:

```bash
./run.sh docs search "approval limit for orders" --mode hybrid --limit 3
```

<!-- output: s10-search-hybrid -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'approval limit for orders' (hybrid)
1. VENDOR-REVIEW@1 p.3  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)>  score 0.0323
   found by: vector #3, keyword #1
   Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: San
2. VENDOR-REVIEW@1 p.1  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>  score 0.0320
   found by: vector #2, keyword #3
   Table 1. Spend and risk by vendor.  Orion Ltd carries the highest risk because it is a single source for sensors.¹ The n
3. VENDOR-REVIEW@1 p.4  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 4)>  score 0.0304
   found by: vector #10, keyword #2
   Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. 
```

The re-ranker orders the fused list again with a few rules and no model: it rewards chunks that hold the question's words,
the exact phrase and the section named in the "where am I" line. The order is the same here, and its scores are not
comparable with the fused ones:

```bash
./run.sh docs search "approval limit for orders" --mode rerank --limit 3
```

<!-- output: s10-search-rerank -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'approval limit for orders' (rerank)
1. VENDOR-REVIEW@1 p.3  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)>  score 0.4333
   found by: vector #3, keyword #1
   Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: San
2. VENDOR-REVIEW@1 p.1  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>  score 0.0500
   found by: vector #2, keyword #3
   Table 1. Spend and risk by vendor.  Orion Ltd carries the highest risk because it is a single source for sensors.¹ The n
3. VENDOR-REVIEW@1 p.4  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 4)>  score 0.0333
   found by: vector #10, keyword #2
   Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. 
```

### Graph expansion

Search finds chunks. The graph adds what is linked to them: from an entity, the walk follows `SUPPLIES` and `SAME_AS` for
at most two steps (and at most 25 links per node), and each neighbor comes with the chunks that mention it:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/retrieval-expansion.cypher
```

<!-- output: s10-expansion -->
```text
hops, neighbor, type, evidence_chunks
1, "Orion Ltd", "Organization", ["VENDOR-REVIEW@1:c003", "VENDOR-REVIEW@1:c009", "VENDOR-REVIEW@1:c002", "VENDOR-REVIEW@1:c004"]
2, "Orion Limited", "Organization", ["VENDOR-REVIEW@1:c004"]
2, "sensors", "Product", ["VENDOR-REVIEW@1:c002"]
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-expansion-table-dark.png">
    <img src="images/one-pdf/one-pdf-expansion-table-light.png" alt="Neo4j Browser table of the neighbors of Sensor-Y. At one step Orion Ltd with four evidence chunks, at two steps Orion Limited with one chunk and sensors with one chunk." width="900">
  </picture>
</p>

Queries `examples/one-pdf/queries/retrieval-expansion.cypher` (the table) and `examples/one-pdf/queries/view-expansion.cypher`
(the graph, drawn under "In the graph" at the end of this stage). A search for "Sensor-Y" finds page 3. The walk adds "Orion Ltd" and, through the merge, "Orion Limited", whose
only mention is the footnote chunk on page 1.

How well each mode does is measured in stage 12.

**Limits.** The embedder of this capture is the hashing fallback: it matches words, not meaning, so "What is the notice period?" is declined although the PDF holds the answer.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-keyword-dark.png">
    <img src="images/one-pdf/one-pdf-keyword-light.png" alt="Neo4j Browser graph of the keyword search hits. Three numbered yellow chunk nodes hang from gray section nodes and the blue document node." width="900">
  </picture>
</p>

The three chunks the keyword search ranks highest, each on the section and document it sits in. Query `examples/one-pdf/queries/view-keyword.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-keyword.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-keyword.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-keyword -->
```text
Nodes drawn: 6
  Chunk           3
  Section         2
  Document        1
Relationships drawn: 5
  HAS_CHUNK       3
  HAS_SECTION     2
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-vector-dark.png">
    <img src="images/one-pdf/one-pdf-vector-light.png" alt="Neo4j Browser graph of the four chunks nearest to chunk 10 by vector. Numbered yellow chunk nodes hang from gray section nodes and the blue document node." width="900">
  </picture>
</p>

The four chunks nearest to chunk `c010` by vector, each on its section and document. Query `examples/one-pdf/queries/view-vector.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-vector.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-vector.cypher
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

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-expansion-dark.png">
    <img src="images/one-pdf/one-pdf-expansion-light.png" alt="Neo4j Browser graph of purple entity nodes. Sensor-Y is joined to Orion Ltd by SUPPLIES, Orion Ltd to sensors by SUPPLIES, and Orion Limited to Orion Ltd by SAME_AS." width="900">
  </picture>
</p>

The walk from `Sensor-Y` over `SUPPLIES` and `SAME_AS`, up to two steps. Query `examples/one-pdf/queries/view-expansion.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-expansion.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-expansion.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-expansion -->
```text
Nodes drawn: 4
  Entity          4
Relationships drawn: 3
  SUPPLIES        2
  SAME_AS         1
```


## Stage 11: answer with citations

Stage 11 of 13. **In:** A question. **Out:** A checked answer on one rung of the ladder, with the page and the chunk it cites. Previous: [Stage 10](#stage-10-retrieve). Next: [Stage 12](#stage-12-evaluate). Flow guide: [Use and operate](flow/07-use-and-operate.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-answer-dark.svg">
    <img src="images/one-pdf/one-pdf-answer-light.svg" alt="Answer. A question is routed to one of five paths, evidence is gathered, an extractive writer quotes it, a claim checker removes unsupported claims, the answer ladder picks one of four rungs, and the cited answer names the page and chunk." width="900">
  </picture>
</p>

`docs ask` first picks a route from the shape of the question, then gathers the evidence for that route, writes an answer
that only quotes it, and removes any claim the evidence does not support. The answer is on one of four rungs of a ladder:
`ANSWER`, `ANSWER WITH A WARNING`, `PARTIAL ANSWER` and `COULD NOT ANSWER`. Each source line names the document, the
version, the page, the section and the box.

| Route | For | Evidence it reads |
|---|---|---|
| `simple_fact` | one fact in the text | search plus re-rank |
| `linked` | how things are linked | search, then the graph walk (stage 10) |
| `counting` | count, list, filter | a guarded Cypher query |
| `sheet` | a value in a table | the `Table` node |
| `big_picture` | the whole collection | the community summaries |

One question for each route, in this order:

```bash
./run.sh docs ask "What does the vendor risk review cover?"
```

<!-- output: s11-ask-fact -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

This review covers the three vendors under the supply agreement. [E1]

Sources:
  [E1] Vendor Review 1, page 1, Vendor risk review (valid from 2026-11-01, box (0.1, 0.1, 0.8, 0.1))
```

```bash
./run.sh docs ask "Who supplies Sensor-Y?"
```

<!-- output: s11-ask-linked -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: linked (the answer needs links between things, so search is followed by a short graph walk)

Orion Ltd supplies Sensor-Y ("Orion Ltd supplies Sensor-Y for the Rotterdam site") [E1]

Sources:
  [E1] Vendor Review 1, page 3, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.9, 0.2))
```

The `linked` answer cites page 3 and quotes the sentence the fact was taken from.

```bash
./run.sh docs ask "How many organizations are in the documents?"
```

<!-- output: s11-ask-counting -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: counting (counting, listing or filtering is a query, not a reading)

3 things of type Organization: ABC Ltd; Globex; Orion Ltd [E1, E2, E3, E4]

Sources:
  [E1] query result
  [E2] Vendor Review 1, page 1, 1. Vendors in scope (valid from 2026-11-01, box (0.1, 0.2, 0.3, 0.2))
  [E3] Vendor Review 1, page 1, 1. Vendors in scope (valid from 2026-11-01, box (0.1, 0.2, 0.3, 0.2))
  [E4] Vendor Review 1, page 1, 1. Vendors in scope (valid from 2026-11-01, box (0.1, 0.2, 0.3, 0.2))
```

```bash
./run.sh docs ask "What is the spend of Globex?"
```

<!-- output: s11-ask-sheet -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (a value in a table is read from the table itself)

Globex, Spend: 3.0 (table with columns Vendor, Region, Spend, Risk) [E1]

Sources:
  [E1] Vendor Review 1, page 1 (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

```bash
./run.sh docs ask "Give an overview across all documents"
```

<!-- output: s11-ask-big -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: big_picture (a question about the whole collection, answered from community summaries)

ABC Ltd / Widget-X / bearings: 3 linked entities across 1 document(s) (Vendor Review). Main entities: ABC Ltd (Organization), Widget-X (Product), bearings (Product). Links: 2 SUPPLIES. Evidence: ABC Ltd supplies Widget-X in the EU region. Evidence: - ABC Ltd supplies bearings. [E1] Orion Ltd / Sensor-Y / sensors: 3 linked entities across 1 document(s) (Vendor Review). Main entities: Orion Ltd (Organization), Sensor-Y (Product), sensors (Product). Links: 2 SUPPLIES. Evidence: Orion Ltd supplies Sensor-Y for the Rotterdam site. Evidence: - Orion Ltd supplies sensors. [E2]

Sources:
  [E1] query result
  [E2] query result
```

The scanned page answers like any other page, because OCR text is searchable:

```bash
./run.sh docs ask "How many days before expiry must renewal notice be given?"
```

<!-- output: s11-ask-scan -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Renewal notice must be given 90 days before expiry. [E1]

Sources:
  [E1] Vendor Review 1, page 4, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2))
```

### What the page and chunk citation looks like

The printed sources say "page 3" and a section. A citation also holds the chunk. `docs ask --json` prints a different
answer id and a timing on every run, so `scripts/one_pdf_probe.py cite` prints the stable parts:

```bash
uv run python scripts/one_pdf_probe.py cite "Who supplies Sensor-Y?"
```

<!-- output: s11-cite -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
question: Who supplies Sensor-Y?
rung: ANSWER   path: linked
answer: Orion Ltd supplies Sensor-Y ("Orion Ltd supplies Sensor-Y for the Rotterdam site") [E1]
  [E1] fact   VENDOR-REVIEW@1 p.3 c009 box (0.1, 0.1, 0.9, 0.2)  <5. Terms in two columns>
```

`E1` is a fact (a `SUPPLIES` edge); it names the document version, page 3, chunk `c009` and the box on the page.

The same answer drawn as a path is under "In the graph" at the end of this stage.

### Declining, and the questions it misses

A question the documents do not answer gets a decline, not a guess:

```bash
./run.sh docs ask "What is the capital of France?"
```

<!-- output: s11-ask-decline -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[COULD NOT ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

I could not find this. I looked in documents (rerank search).
  Why: the information is not in the documents

Ask with other words, name the document, or send the file that holds the answer.
```

A question that is answerable but not in words the index finds is declined as well, and the closest chunks are shown as
"related, not an answer". The scanned page does say "Renewal notice must be given 90 days before expiry", but the
question below does not share enough words with it:

```bash
./run.sh docs ask "What is the notice period?"
```

<!-- output: s11-ask-missed -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[COULD NOT ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

I could not find this. I looked in documents (rerank search).
  Why: the information is not in the documents

Related, not an answer:
  [E1] Vendor Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.4, 0.3, 0.4)): Table 1. Spend and risk by vendor.

Orion Ltd carries the highest risk because it is a single source
  [E2] Vendor Review 1, page 4, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2)): Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 
  [E3] Vendor Review 1, page 3, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.9, 0.2)): Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procu

Ask with other words, name the document, or send the file that holds the answer.
```

This is a limit of the word-matching embedder and the rule-based extractor, not a hidden success.

### One question for each content type

The same page and chunk citation, for every content type of the sample, from `examples/one-pdf/gold/content-types.json`.
`path` is the route, `rung` is the rung of the ladder, and `cited` is where the answer was taken from:

```bash
uv run python scripts/one_pdf_probe.py by-type examples/one-pdf/gold/content-types.json
```

<!-- output: s11-by-type -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
content type            rung     path         cited                             question
paragraph and heading   ANSWER   simple_fact  p.1 c001                          What does the vendor risk review cover?
list                    WARNING  linked       p.1 c002                          Who supplies bearings?
table                   ANSWER   sheet        p.1 c003                          What is the spend of Globex?
figure (picture chart)  ANSWER   simple_fact  p.2 c007, p.2 c006, p.1 c003      What is the spend in the EU region?
caption                 ANSWER   simple_fact  p.2 c005, p.2 c007                What does Figure 1 show?
footnote                ANSWER   simple_fact  p.1 c004                          What is Orion Limited?
link                    DECLINE  simple_fact  none; related p.1 c001, p.4 c010  Where is the supply agreement link?
two columns             ANSWER   simple_fact  p.3 c009                          Who is the contact for Rotterdam?
scanned page            ANSWER   simple_fact  p.4 c010                          How many days before expiry must renewal notice be given?
equation                DECLINE  simple_fact  none; related p.2 c008            How is the score calculated from spend and incidents?
vector chart            ANSWER   simple_fact  p.2 c007                          What does Figure 2 draw?
header and footer       DECLINE  simple_fact  none                              What does the footer say?
```

Read it as an honest map. The paragraph, table, figure, caption, footnote, two-column text and scanned page are answered
and cited. The list is answered with a warning. The link, the equation and the header and footer decline: their content
did not reach a chunk (the link address, the footer) or has no way to be read as a formula (the equation, which is found
only as related text).

**Limits.** An answer is built only from retrieved evidence, so a question the rules or the stand-in embedder miss is declined, as the notice period question below shows.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-citation-path-dark.png">
    <img src="images/one-pdf/one-pdf-citation-path-light.png" alt="Neo4j Browser graph of the citation path. The blue document node leads to the section Terms in two columns, then to chunk 9, then to the mention Orion Ltd and the entity Orion Ltd, which supplies the entity Sensor-Y." width="900">
  </picture>
</p>

The same answer as a path from the document to the entity, the way a citation is followed back to the PDF. Open page 3 of the PDF at the box in the citation and the sentence is there. Query `examples/one-pdf/queries/view-citation-path.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-citation-path.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-citation-path.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-citation-path -->
```text
Nodes drawn: 6
  Entity          2
  Chunk           1
  Document        1
  Mention         1
  Section         1
Relationships drawn: 5
  HAS_CHUNK       1
  HAS_MENTION     1
  HAS_SECTION     1
  RESOLVES_TO     1
  SUPPLIES        1
```


## Stage 12: evaluate

Stage 12 of 13. **In:** The finished graph and the gold files in `examples/one-pdf/gold/`. **Out:** Scores, a pass or a fail and the metrics. Previous: [Stage 11](#stage-11-answer-with-citations). Next: [Stage 13](#stage-13-re-run-update-and-remove). Flow guide: [Use and operate](flow/07-use-and-operate.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-evaluate-dark.svg">
    <img src="images/one-pdf/one-pdf-evaluate-light.svg" alt="Evaluate. Five checks run on the finished graph and index: integrity rules, entity precision and recall against a marked sample, search recall, the golden answer questions and answer quality. The result is a pass or a regression." width="900">
  </picture>
</p>

Checks that run on the finished graph. Each uses a small gold file of this one PDF in `examples/one-pdf/gold/`, and the
integrity rules of stage 8.

Entities: precision and recall by class, against a marked sample and a floor of 0.90. This one fails on purpose, and the
command exits with status 1, so a regression cannot pass unseen:

```bash
./run.sh docs graph eval examples/one-pdf/gold/entities.json
```

<!-- output: s12-entity-eval -->
```text
class          precision  recall  (marked sample, floor 0.90)
Amount              1.00    1.00
Location            1.00    1.00
Obligation          1.00    0.50  BELOW FLOOR
Organization        1.00    1.00
Person              1.00    1.00
Product             1.00    1.00
Regulation          1.00    1.00
  missed: VENDOR-REVIEW@1: Obligation '90 days before expiry'
evaluation: below the floor
```

The missed item is the `90 days before expiry` obligation of the scanned page (see stage 8). Every other class is perfect.

Search: does the right chunk come in the top three, for each mode (with and without the "where am I" line):

```bash
./run.sh docs search-eval examples/one-pdf/gold/search.json
```

<!-- output: s12-search-eval -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
5 questions, right chunk in the top 3
strategy                      recall    mrr
keyword (no context)            1.00   0.90
vector (no context)             1.00   0.90
hybrid (no context)             1.00   0.90
rerank (no context)             1.00   1.00
keyword (with context)          1.00   0.87
vector (with context)           1.00   0.90
hybrid (with context)           1.00   0.90
rerank (with context)           1.00   1.00
```

Answers: the golden questions, each with the expected rung and route, and one that must be declined:

```bash
./run.sh docs ask-eval examples/one-pdf/gold/answers.json
```

<!-- output: s12-ask-eval -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
Answer evaluation (golden questions)

  ok   ANSWER   linked      Who supplies Sensor-Y?
  ok   ANSWER   counting    How many organizations are in the documents?
  ok   ANSWER   sheet       What is the spend of Globex?
  ok   ANSWER   simple_fact How many days before expiry must renewal notice be given?
  ok   ANSWER   big_picture Give an overview across all documents
  ok   DECLINE  simple_fact What is the capital of France?

6 of 6 as expected
1 declined (the set holds questions with no answer on purpose)
faithfulness 1.000 over 6 claims (judge: lexical)
citation precision 0.667 over 9 citations (each needed for its claim)
```

Quality of the answers (faithfulness, context precision and recall, answer relevance) and the canary questions, which are
asked again after every change to see that nothing moved:

```bash
./run.sh docs quality examples/one-pdf/gold/answers.json
```

<!-- output: s12-quality -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
Answer quality over 5 answered golden questions (3 name a document)

  faithfulness       1.00
  context precision  1.00
  context recall     1.00
  answer relevance   0.83
  judged faithful    1.00 (lexical judge)
```

```bash
./run.sh docs canary examples/one-pdf/gold/answers.json
```

<!-- output: s12-canary -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
Canary: 2 of 2 as expected
```

Operations metrics: questions and rungs, answer time, cost, and the health of the graph:

```bash
./run.sh docs metrics
```

<!-- output: s12-metrics -->
```text
Operations metrics

  documents stored        1
  parse failures          0 of 1 files read
    by file type          none
  files in review         0 (from the last ingest)
  freshness               0.0 days since the last ingest
  questions               21
    answered              16 (76%)
    partial               0 (0%)
    declined              5 (24%)
  thumbs-up rate          no votes yet
  p95 answer time         380.8 ms
  cost per 1,000 pages    $0.043875 (compute time at an assumed $0.10 per hour)
  cost per question       $0.00000836 (ingest compute spread over the questions asked)
  graph health            Entity 15, Canonical 14, Mention 21, SAME_AS 1, Fact 5, REFERS_TO 0, Review 0
    duplicate-looking     0
    super nodes           0 (more than 50 facts)
    no evidence           0 entities with no mention
```

`p95 answer time` and the cost lines vary from run to run; this is one run.

**Limits.** The gold files are small and made for this one PDF, so the scores show that the checks work and say little about quality on other documents. The entity check fails on purpose, and the canary and metrics vary from run to run.

### In the graph

Not applicable: the evaluation reads the finished graph and the gold files and writes scores, not nodes or relationships, so there is nothing to draw.

## Stage 13: re-run, update and remove

Stage 13 of 13. **In:** A re-run, a changed file or a delete request. **Out:** Only what changed is rebuilt, or nothing of the document is left. Previous: [Stage 12](#stage-12-evaluate). Next: [content types at every stage](#content-types-at-every-stage). Flow guide: [Use and operate](flow/07-use-and-operate.md). [Contents](#contents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-lifecycle-dark.svg">
    <img src="images/one-pdf/one-pdf-lifecycle-light.svg" alt="Re-run, update, remove. Re-ingest compares file hashes, reads only what is new or changed, rebuilds the graph and the index, and keeps old versions with valid dates. Delete removes a document and everything only it supported, and the audit trail records both." width="900">
  </picture>
</p>

A document is identified by its key and version (`VENDOR-REVIEW@1`), and a file is new, changed or unchanged by its hash.
`docs reingest` reads a folder, and `--dry-run` says what it would do without writing.

Re-running the folder that is already loaded changes nothing:

```bash
./run.sh docs reingest examples/one-pdf/input --dry-run
```

<!-- output: s13-reingest-same -->
```text
would read 0 file(s): 0 new, 0 changed; 1 unchanged
```

`examples/one-pdf/update/` holds version 2 of the same PDF (it says "60 days written notice" where version 1 says 90,
valid from 2026-12-01). A dry run shows it as new, and says version 1 is no longer in the folder (`--prune` would remove it;
here it is kept):

```bash
./run.sh docs reingest examples/one-pdf/update --dry-run
```

<!-- output: s13-reingest-dry -->
```text
would read 1 file(s): 1 new, 0 changed; 0 unchanged
  new      vendor-review.pdf  (VENDOR-REVIEW@2)
  missing  VENDOR-REVIEW@1  (no file in the folder; --prune removes it)
```

Load it, then build the index and the graph again, which also rebuilds the entity graph and the communities:

```bash
./run.sh docs reingest examples/one-pdf/update
```

<!-- output: s13-reingest -->
```text
read 1 file(s): 1 new, 0 changed; 0 unchanged
  new      vendor-review.pdf  (VENDOR-REVIEW@2)
  missing  VENDOR-REVIEW@1  (no file in the folder; --prune removes it)
stored: 1 document(s), 0 sent to review

  entity graph rebuilt: 16 entities, 10 facts
  communities rebuilt: 2
  search index: embedded 20 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

```bash
./run.sh docs index
```

<!-- output: s13-index -->
```text
embedded 20 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

```bash
./run.sh docs graph build
```

<!-- output: s13-graph -->
```text
graph run graph-a0af82b9ec (extractor rules, cache hits 0)
entities: Amount 1, Location 2, Obligation 2, Organization 3, Person 1, Product 5, Regulation 1
mentions 42, facts 10, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: Orion Limited = Orion Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:orion-limited>organization:orion-ltd]
left out by the checker: 0
integrity: ok (4 rules)
communities: 2 built, 6 entities grouped
```

Both versions are now stored, each with its valid dates:

```bash
./run.sh docs show
```

<!-- output: s13-versions -->
```text
documents: 2
  VENDOR-REVIEW@1        Vendor Review  (valid 2026-11-01 to now)
  VENDOR-REVIEW@2        Vendor Review  (valid 2026-12-01 to now)
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/counts.cypher
```

<!-- output: s13-counts-two -->
```text
label, nodes
"Chunk", 20
"Community", 2
"Document", 2
"Entity", 16
"Figure", 2
"GraphRun", 1
"Mention", 42
"Section", 12
"Table", 2
```

The question of version 2 gets the answer of both versions, newest first, with a warning, because version 1 has no
end date and so still applies. With `--as-of` before version 2 starts, only version 1 answers:

```bash
./run.sh docs ask "How many days written notice may either party give to end the agreement?"
```

<!-- output: s13-ask-versions -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER WITH A WARNING]  route: simple_fact (a single fact is found by search and re-rank)

Newest (Vendor Review 2, valid from 2026-12-01 onward): Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: Santosh Shinde. Deliveries arrive on Tuesday and Friday. Damaged goods are reported within five days. Spare sensors are held at the site. ABC Ltd supplies Widget-X in the EU region. Either party may end the agreement with 60 days written notice. Personal data is handled under GDPR. Prices are fixed for one year. Invoices are paid within thirty days. Disputes go to the buyer first. [E2]
Older (Vendor Review 1, valid from 2026-11-01 onward): Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: Santosh Shinde. Deliveries arrive on Tuesday and Friday. Damaged goods are reported within five days. Spare sensors are held at the site. ABC Ltd supplies Widget-X in the EU region. Either party may end the agreement with 90 days written notice. Personal data is handled under GDPR. Prices are fixed for one year. Invoices are paid within thirty days. Disputes go to the buyer first. [E1]
  ! Vendor Review has versions that differ; the newest is 2
  Why: the documents disagree

Sources:
  [E1] Vendor Review 1, page 3, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.9, 0.2))
  [E2] Vendor Review 2, page 3, 5. Terms in two columns (valid from 2026-12-01, box (0.1, 0.1, 0.9, 0.2))
```

```bash
./run.sh docs ask "How many days written notice may either party give to end the agreement?" --as-of 2026-11-15
```

<!-- output: s13-ask-as-of -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Either party may end the agreement with 90 days written notice. [E1]

Sources:
  [E1] Vendor Review 1, page 3, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.9, 0.2))
```

Honest note: nothing sets `valid_to` on version 1 when version 2 arrives. If you want version 1 to stop answering, give it a
`valid_to` in its manifest, or delete it.

Delete removes the document and everything only it supported (mentions, entities and facts that no other document uses).
First version 2:

```bash
./run.sh docs delete VENDOR-REVIEW@2
```

<!-- output: s13-delete-v2 -->
```text
deleted VENDOR-REVIEW@2; removed: Document 1, Section 6, Chunk 10, Table 1, Figure 1, Mention 21, Entity 1, Fact 5
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/counts.cypher
```

<!-- output: s13-counts-one -->
```text
label, nodes
"Chunk", 10
"Community", 2
"Document", 1
"Entity", 15
"Figure", 1
"GraphRun", 1
"Mention", 21
"Section", 6
"Table", 1
```

Then version 1, which leaves the database without documents. The `GraphRun` node, the record of the last build, stays:

```bash
./run.sh docs delete VENDOR-REVIEW@1
```

<!-- output: s13-delete-v1 -->
```text
deleted VENDOR-REVIEW@1; removed: Document 1, Section 6, Chunk 10, Table 1, Figure 1, Mention 21, Entity 15, Fact 5
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/counts.cypher
```

<!-- output: s13-counts-none -->
```text
label, nodes
"GraphRun", 1
```

Both deletes are in the audit trail (times are UTC):

```bash
./run.sh docs audit --action delete
```

<!-- output: s13-audit -->
```text
audit trail: 2 events
  2026-12-03T11:24:18+00:00  user     delete    VENDOR-REVIEW@2  {"removed": {"Chunk": 10, "Document": 1, "Entity": 1, "Fact": 5, "Figure": 1, "Mention": 21, "Section": 6, "Table": 1}}
  2026-12-03T11:25:04+00:00  user     delete    VENDOR-REVIEW@1  {"removed": {"Chunk": 10, "Document": 1, "Entity": 15, "Fact": 5, "Figure": 1, "Mention": 21, "Section": 6, "Table": 1}}
```

Loading the original folder again brings the graph back, the same as before:

```bash
./run.sh docs reingest examples/one-pdf/input
```

<!-- output: s13-rerun -->
```text
read 1 file(s): 1 new, 0 changed; 0 unchanged
  new      vendor-review.pdf  (VENDOR-REVIEW@1)
stored: 1 document(s), 0 sent to review

  entity graph rebuilt: 15 entities, 5 facts
  communities rebuilt: 2
  search index: embedded 10 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

```bash
./run.sh docs index
```

<!-- output: s13-rerun-index -->
```text
embedded 10 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

```bash
./run.sh docs graph build
```

<!-- output: s13-rerun-graph -->
```text
graph run graph-f8530ba7d6 (extractor rules, cache hits 0)
entities: Amount 1, Location 2, Obligation 1, Organization 3, Person 1, Product 5, Regulation 1
mentions 21, facts 5, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: Orion Limited = Orion Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:orion-limited>organization:orion-ltd]
left out by the checker: 0
integrity: ok (4 rules)
communities: 2 built, 6 entities grouped
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/counts.cypher
```

<!-- output: s13-counts-again -->
```text
label, nodes
"Chunk", 10
"Community", 2
"Document", 1
"Entity", 15
"Figure", 1
"GraphRun", 1
"Mention", 21
"Section", 6
"Table", 1
```

**Limits.** Version 1 keeps answering after version 2 is loaded unless it has a `valid_to` or is deleted, and deleting every document leaves the `GraphRun` record of the last build.

### In the graph

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-versions-two-dark.png">
    <img src="images/one-pdf/one-pdf-versions-two-light.png" alt="Neo4j Browser graph after the update. Two blue document nodes, version 1 and version 2, each with its own gray section nodes and numbered yellow chunk nodes." width="900">
  </picture>
</p>

After the update: both versions of the document are in the graph, each with its own sections and chunks. This is the "before" of the removal below. Query `examples/one-pdf/queries/view-versions.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-versions.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-versions.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-versions-two -->
```text
Nodes drawn: 34
  Chunk          20
  Section        12
  Document        2
Relationships drawn: 32
  HAS_CHUNK      20
  HAS_SECTION    12
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf/one-pdf-versions-one-dark.png">
    <img src="images/one-pdf/one-pdf-versions-one-light.png" alt="Neo4j Browser graph after version 2 is deleted. One blue document node, version 1, with its gray section nodes and numbered yellow chunk nodes." width="900">
  </picture>
</p>

After version 2 is deleted: only version 1 is left, so every node of version 2 is gone and version 1 is untouched. This is the "after". Query `examples/one-pdf/queries/view-versions.cypher`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-versions.cypher
uv run python scripts/view_counts.py examples/one-pdf/queries/view-versions.cypher
```

What the picture draws, counted from the same query:

<!-- output: view-counts-versions-one -->
```text
Nodes drawn: 17
  Chunk          10
  Section         6
  Document        1
Relationships drawn: 16
  HAS_CHUNK      10
  HAS_SECTION     6
```


## Content types at every stage

Where each content type is at each stage, for the whole journey:

| Content type | Parse (3) | Chunk (4) | Embed (5) | Extract and resolve (6, 7) | Retrieve and answer (10, 11) |
|---|---|---|---|---|---|
| Headings and sections | `heading` | `Section` node, in every "where am I" line | in the chunk text | none | cited as the section |
| Paragraphs | `paragraph` | `c001` and others | vector and full-text | entities if a rule matches | `ANSWER`, page and chunk |
| Lists | `list` | `c002`, never cut | vector and full-text | three `SUPPLIES` edges | `ANSWER WITH A WARNING` through the graph walk |
| Tables | `table` with rows | `Table` node and summary chunk `c003` | summary chunk | three organizations | `ANSWER` from the table, page and box |
| Images and figures | `figure` with points | `Figure` node and summary chunk `c006` | summary chunk | none | `ANSWER` from the summary and caption |
| Captions | `paragraph` | next to the figure, `c007` | vector and full-text | none | `ANSWER`, not linked to the figure |
| Footnotes | `paragraph` | joined to `c004` | vector and full-text | `Orion Limited` merged into `Orion Ltd` | `ANSWER` |
| Links | address not read | none | none | none | declines |
| Multi-column text | `paragraph`, order kept | `c009` | vector and full-text | ten entities | `ANSWER` |
| Scanned and OCR pages | OCR `paragraph` | `c010` | vector and full-text | none (rule miss) | `ANSWER`, page 4 |
| Equations | `paragraph` | `c008` | vector and full-text | none | declines, shown as related text |
| Vector charts | loose `paragraph` elements | `c007`, `c008` | vector and full-text | none | the caption answers, the numbers do not |
| Header and footer | `header`, `footer` | not chunked, in metadata | none | none | declines |

## What it does not do

The content-type coverage, in one table:

| Content type | Status | What happens |
|---|---|---|
| Headings and sections | handled | Heading level from font size; a `Section` node for each heading, all hanging from the document |
| Paragraphs | handled | Chunks with a "where am I" line, in reading order |
| Lists | handled | One `list` element, kept whole in one chunk |
| Tables | handled for aligned text | Rows kept as data in a `Table` node, a summary chunk for search; tables drawn only with ruled lines and no aligned text are not read |
| Images and figures | partial | A picture is a `Figure` node; the numbers of a chart picture are read only when printed on it; nothing else in the picture is understood (no vision model) |
| Captions | partial | Plain paragraphs near the figure or table, not linked to it |
| Footnotes | partial | Plain paragraphs, joined to a chunk; the marker stays in the text and is not linked to the note; the note's content is still extracted |
| Links | not handled | The visible words are kept; the address in the file is ignored |
| Multi-column text | partial | Reading order is correct; the columns end up as one paragraph |
| Scanned and OCR pages | handled with limits | OCR text is searchable and cited with its page; it takes the section above it; quality depends on the engine; handwriting is not verified |
| Equations | not handled in PDF | The line is plain text; no equation element or LaTeX |
| Vector charts | not handled | The numbers come out as loose paragraphs, in the wrong order |
| Header and footer | handled | Marked, kept once in the document metadata, not chunked |

Other limits that showed up on this page:

- The extractor is rule based and offline. It finds what its rules describe and misses the rest, as the scanned page and
  the failed entity check show. A model-based extractor can replace it through the same interface; none is bundled.
- The page was captured with the offline fallbacks, so the embedder is a hashing stand-in: it matches words, not meaning. "What is the notice period?" is declined although the
  PDF holds the answer.
- No ClamAV is installed here, so the malware scan is the local signature check.
- This page asks as a name and groups the caller states (the labeled stated mode); a Keycloak sign-in proves who is asking instead (`docs/sign-in.md`). Personal data masking is outside this page.
- Version 1 keeps answering after version 2 is loaded unless it has a `valid_to` or is deleted.
- Deleting every document leaves the `GraphRun` record of the last build.
- One PDF has no cross-document links, so there is nothing to join to. The entity graph of several documents is in the
  [flow guides](flow/05-graph-building.md).

## Run it yourself

You need Docker running and [uv](https://docs.astral.sh/uv/) installed (the [prerequisites](reference.md#prerequisites) list versions and ports). The Neo4j Browser screenshots also need Google Chrome, and a failed screenshot only warns. No API keys or network are needed after the first image pull. The terms are in the [glossary](glossary.md).

The whole page can be re-created from a clean database with one command. It resets the demo data, runs all thirteen
stages, takes the screenshots, fills this page and leaves Neo4j running with the one PDF loaded again:

```bash
./scripts/capture_one_pdf.sh
```

Or step by step, with Neo4j up:

```bash
./run.sh up
./run.sh docs ingest examples/one-pdf/input
./run.sh docs index
./run.sh docs graph build
./run.sh docs search "approval limit for orders"
./run.sh docs ask "How many days before expiry must renewal notice be given?"
./run.sh docs graph eval examples/one-pdf/gold/entities.json
```

To get the normal demo back afterwards: `./run.sh reset && ./run.sh up && ./run.sh demo`.
