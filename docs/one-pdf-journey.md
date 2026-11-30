# One PDF into a knowledge graph

See also: [the flow guides](flow/README.md), [document types](document-types.md), [the stage checklist](stage-checklist.md) and the [README](../README.md).

This page follows ONE PDF from the file on disk to a knowledge graph you can look at in Neo4j Browser. The PDF is small
and holds every content type the reader meets: headings, paragraphs, a list, a table, pictures with captions, a footnote,
a link, two columns, a scanned page, an equation and a chart drawn as shapes. Where the proof of concept does not handle
one of them, the page says so and shows what it does instead.

This is phase 1: building the graph and showing it. Answering questions is only touched on at the end of the build.

Every output below was captured from a real run (`scripts/capture_one_pdf.sh`), and a test checks that this page still
matches the saved files in `examples/one-pdf/output/`. Nothing on this page is typed in by hand.

## Contents

1. [The journey at a glance](#the-journey-at-a-glance)
2. [The PDF](#the-pdf)
3. [Step 1: scan and intake](#step-1-scan-and-intake)
4. [Step 2: parse the pages into typed elements](#step-2-parse-the-pages-into-typed-elements)
5. [Step 3: chunk and load the document graph](#step-3-chunk-and-load-the-document-graph)
6. [Step 4: extract, resolve and build the entity graph](#step-4-extract-resolve-and-build-the-entity-graph)
7. [Step 5: the finished graph in Neo4j](#step-5-the-finished-graph-in-neo4j)
8. [Step 6: index and ask](#step-6-index-and-ask)
9. [One trace for each content type](#one-trace-for-each-content-type)
10. [How the graph is presented and visualized](#how-the-graph-is-presented-and-visualized)
11. [What it does not do](#what-it-does-not-do)
12. [Run it yourself](#run-it-yourself)

## The journey at a glance

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/one-pdf-journey-dark.svg">
    <img src="images/one-pdf-journey-light.svg" alt="The journey of one PDF into a knowledge graph in ten steps: the PDF, scan and intake, parse, chunk, extract, resolve, load into Neo4j, index, ask, and see the graph." width="900">
  </picture>
</p>

| Step | What happens | Command that shows it |
|---|---|---|
| Scan and intake | The file is hashed, its true type is read from the bytes, and it is checked before any reader sees it | `uv run python scripts/flow_probe.py intake examples/one-pdf/input/vendor-review.pdf` |
| Parse | Each page becomes typed elements (heading, paragraph, list, table, figure) with a page and a box | `uv run python scripts/flow_probe.py source examples/one-pdf/input/vendor-review.pdf` |
| Chunk | Elements become sections and chunks, each starting with a "where am I" line | `./run.sh docs show --doc VENDOR-REVIEW@1` |
| Extract | Entities and relations are found in each chunk, each with a confidence and the sentence it came from | `./run.sh docs graph build` |
| Resolve | The same thing written two ways is merged with a link that can be undone | `./run.sh docs graph build` |
| Load into Neo4j | Documents, sections, chunks, tables, figures, mentions and entities are nodes joined by relationships | `./run.sh docs ingest examples/one-pdf/input` |
| Index | Every chunk gets a keyword entry and a vector | `./run.sh docs index` |
| Ask | A question finds chunks by keyword and vector, and the answer cites the page | `./run.sh docs ask "..."` |
| See the graph | The same data is drawn in Neo4j Browser | `examples/one-pdf/queries/` |

## The PDF

`examples/one-pdf/input/vendor-review.pdf` has four pages. It is built by code (`scripts/make_one_pdf_sample.py`) so it is
the same every time, and `manifest.json` beside it gives the document an id, a version and a valid-from date.

<p align="center">
  <img src="images/one-pdf/input-pages.png" alt="The four pages of the sample PDF side by side. Page 1 has a heading, a list, a table with a caption and a footnote. Page 2 has a chart picture with a caption, a chart drawn as shapes and an equation. Page 3 has two columns. Page 4 is a scanned page." width="900">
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

<!-- output: j01-input -->
```text
examples/one-pdf/input/vendor-review.pdf  (64,747 bytes, sha256 a4478adc0dc5)
  binary file; the next step shows what is read from it
examples/one-pdf/input/manifest.json  (189 bytes, sha256 26af709453da)
  | {
  |   "documents": [
  |     {
  |       "file": "vendor-review.pdf",
  |       "key": "VENDOR-REVIEW",
  |       "title": "Vendor Review",
  |       "version": "1",
  |       "valid_from": "2026-11-01"
  |     }
  |   ]
  | }
```

## Step 1: scan and intake

Before any reader sees the file, the front door hashes it, finds the true type from the first bytes (not from the name)
and runs the checks. A file that fails is held and shown to a person; this one passes.

```bash
uv run python scripts/flow_probe.py intake examples/one-pdf/input/vendor-review.pdf
```

<!-- output: j02-intake -->
```text
malware scanner: none installed (local signature check only)
{"file": "vendor-review.pdf", "true_type": "pdf", "sha256": "a4478adc0dc5", "notes": [], "stopped": null}
```

The source's access rules are copied onto the document as metadata. They are stored and shown, never enforced:

```bash
uv run python scripts/flow_probe.py acl examples/one-pdf/input
```

<!-- output: j02-acl -->
```text
{"id": "VENDOR-REVIEW@1", "access_rules": ["fs-owner:santosh", "fs-mode:-rw-r--r--"]}
```

Honest note: no ClamAV is installed on this machine, so the malware scan is the local signature check only (the
scanner line says so). Pointing the proof of concept at a real scanner is a deployment choice, see
[protection](protection.md).

## Step 2: parse the pages into typed elements

The PDF reader runs a list of element extractors on every page (text, tables, pictures, scans, forms) and puts the
blocks in reading order. The inventory, by type:

```bash
uv run python scripts/flow_probe.py source examples/one-pdf/input/vendor-review.pdf
```

<!-- output: j03-source -->
```text
examples/one-pdf/input/vendor-review.pdf
  true type: pdf   reader: pdf   blocks: 27 (figure 1, footer 1, header 1, heading 6, list 1, paragraph 16, table 1)
```

27 elements. Each one has a page and a box (left, top, right, bottom, as shares of the page), so any element can be
traced back to where it sits on the page. The next sections look at each content type as the reader returned it.

### Headings and sections

Heading levels come from the font size against the body text. Six headings were found:

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds heading
```

<!-- output: j03-headings -->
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
caption "Table 1. ..." and the footnote text come out as paragraphs too (the next steps show what that means). Page 1:

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds paragraph --page 1
```

<!-- output: j03-text -->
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

<!-- output: j03-list -->
```text
{"kind": "list", "page": 1, "box": [0.05, 0.15, 0.28, 0.21], "text": "- ABC Ltd supplies bearings\n- Globex supplies seals\n- Orion Ltd supplies sensors", "parser": "pdf"}
```

### Tables

A table with aligned columns becomes a `table` element that keeps its rows as data (the whole row list is in the graph,
see the trace below):

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --kinds table
```

<!-- output: j03-table -->
```text
{"kind": "table", "page": 1, "box": [0.05, 0.26, 0.8, 0.35], "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nGlobex | US | 3.0 | Medium\nOrion Ltd | APAC | 1.2 |...", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Globex", "US", "3.0", "Medium"], ["Orion Ltd", "APAC", "1.2", "High"]], "parser": "pdf-table"}
```

### Pictures, charts and the equation (page 2)

```bash
uv run python scripts/flow_probe.py blocks examples/one-pdf/input/vendor-review.pdf --page 2
```

<!-- output: j03-figure -->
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

<!-- output: j03-columns -->
```text
{"kind": "heading", "page": 3, "level": 2, "box": [0.05, 0.06, 0.33, 0.07], "text": "5. Terms in two columns", "parser": "pdf"}
{"kind": "paragraph", "page": 3, "box": [0.05, 0.08, 0.95, 0.16], "text": "Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement....", "parser": "pdf"}
```

The reading order is right: the left column is read to its end and then the right column (the trace below shows the
full text). The two columns end up as one paragraph, because the reader orders the lines but does not keep the column
boundary.

### The scanned page

Page 4 has no text layer, only a picture of text. The reader decides per page: a page with almost no text and a picture
that covers it is a scan, and goes to OCR. On this Mac the engine is Apple Vision (Tesseract is the other engine):

```bash
uv run python scripts/flow_probe.py ocr examples/one-pdf/input/vendor-review.pdf --page 4
```

<!-- output: j03-ocr -->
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

<!-- output: j03-links -->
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

<!-- output: j03-furniture -->
```text
{"kind": "header", "page": 1, "box": [0.05, 0.04, 0.2, 0.05], "text": "ACME Vendor Review", "parser": "pdf"}
{"kind": "footer", "page": 1, "box": [0.05, 0.96, 0.19, 0.97], "text": "Confidential - Page 1", "parser": "pdf"}
```

## Step 3: chunk and load the document graph

Elements become sections (one for each heading), and sections hold chunks. A chunk is what search returns. Rules: a
table or a list is never cut in the middle, a table gets a short text summary that search can find, and each chunk starts
with a "where am I" line (document, section path, page). This is the first load into Neo4j.

```bash
./run.sh docs ingest examples/one-pdf/input
```

<!-- output: j04-ingest -->
```text
documents read: 1, sent to review: 0
  VENDOR-REVIEW@1        pdf   valid 2026-11-01 to now            6 sections, 10 chunks, 2 artifacts
store: Document 1, Section 6, Chunk 10, Table 1, Figure 1, Form 0, NEXT 9
integrity: ok (4 rules)
```

```bash
./run.sh docs show --doc VENDOR-REVIEW@1
```

<!-- output: j04-chunks -->
```text
VENDOR-REVIEW@1  Vendor Review  (valid 2026-11-01 to now, parser pdf, sha256 a4478adc0dc5)
  source access rules (stored, not enforced): fs-owner:santosh, fs-mode:-rw-r--r--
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

<!-- output: j04-chunk-list -->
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

<!-- output: j04-sections -->
```text
n, level, page, section, chunks, tables, figures
1, 1, 1, "Vendor risk review", 1, 0, 0
2, 2, 1, "1. Vendors in scope", 1, 0, 0
3, 2, 1, "2. Spend by vendor", 2, 1, 0
4, 2, 2, "3. Spend by region", 3, 0, 1
5, 2, 2, "4. Scoring", 1, 0, 0
6, 2, 3, "5. Terms in two columns", 2, 0, 0
```

The six sections all hang directly from the document (`HAS_SECTION`); the heading level is a property, not a nesting
of nodes. The nesting only shows in the "where am I" line.

## Step 4: extract, resolve and build the entity graph

Each chunk is read by an extractor for the ontology (organizations, people, products, amounts, regulations, locations,
obligations and a few relations). The default extractor is rule based: no model, no keys, the same answer every time. Each
mention keeps the sentence it came from and a confidence. Then names are resolved in layers (exact name, strong id,
normalized name, a judge, a review queue), and entities that are linked by relations form communities.

```bash
./run.sh docs graph build
```

<!-- output: j05-build -->
```text
graph run graph-f4e2708034 (extractor rules, cache hits 0)
entities: Amount 1, Location 2, Obligation 1, Organization 3, Person 1, Product 5, Regulation 1
mentions 21, facts 5, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: Orion Limited = Orion Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:orion-limited>organization:orion-ltd]
left out by the checker: 0
integrity: ok (4 rules)
communities: 2 built, 6 entities grouped
```

Read the middle lines: the mentions became fewer entities (several mentions point to one entity), a few facts were found,
and one merge happened: `Orion Limited = Orion Ltd`. The next sections show where each of them came from.

The entities and the relations, read from Neo4j:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/entities.cypher
```

<!-- output: j05-entities -->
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
"Person", "Priya Nair", 1, ""
"Product", "Sensor-Y", 1, ""
"Product", "Widget-X", 1, ""
"Product", "bearings", 1, ""
"Product", "seals", 1, ""
"Product", "sensors", 1, ""
"Regulation", "GDPR", 1, ""
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/relations.cypher
```

<!-- output: j05-relations -->
```text
relation, source, target, confidence
"SAME_AS", "Orion Limited", "Orion Ltd", 1.0
"SUPPLIES", "ABC Ltd", "Widget-X", 0.9
"SUPPLIES", "ABC Ltd", "bearings", 0.6
"SUPPLIES", "Globex", "seals", 0.6
"SUPPLIES", "Orion Ltd", "Sensor-Y", 0.9
"SUPPLIES", "Orion Ltd", "sensors", 0.6
```

`Orion Limited` is still an entity, but it points to `organization:orion-ltd` in `merged_into`, and a `SAME_AS` link
records the merge with its layer and confidence. Nothing is deleted, so a merge can be undone. The confidence of a
relation shows how it was found: 0.9 for "X supplies Widget-X" (a named product) and 0.6 for "X supplies bearings" (a
plain noun).

Two communities were built from the linked entities:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/communities.cypher
```

<!-- output: j05-communities -->
```text
community, title, entities
"C001", "ABC Ltd / Widget-X / bearings", 3
"C002", "Orion Ltd / Sensor-Y / sensors", 3
```

Each community is one supplier with the named product and the plain-noun product it supplies. `Globex` and `seals` are a
pair of two, which is too small to form a community, so the two groups hold six of the entities.

## Step 5: the finished graph in Neo4j

What the database holds for this one PDF (the `GraphRun` node is the record of the build that made the entities):

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/counts.cypher
```

<!-- output: j06-counts -->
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

<!-- output: j06-relationships -->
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

The document node, with the hash that identifies this exact file:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/document.cypher
```

<!-- output: j06-document -->
```text
id, type, parser, valid_from, sha256, path
"VENDOR-REVIEW@1", "pdf", "pdf", "2026-11-01", "a4478adc0dc5", "examples/one-pdf/input/vendor-review.pdf"
```

## Step 6: index and ask

Every chunk is put in two indexes: a full-text index for words, and a vector index for similarity. The vectors come from a
hashing embedder, which counts words: it is a stand-in that needs no model, and it matches words, not meaning.

```bash
./run.sh docs index
```

<!-- output: j07-index -->
```text
embedded 10 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/indexes.cypher
```

<!-- output: j07-indexes -->
```text
name, type, on, state
"chunk_text", "FULLTEXT", ["Chunk"], "ONLINE"
"chunk_vec", "VECTOR", ["Chunk"], "ONLINE"
"entity_names", "FULLTEXT", ["Entity"], "ONLINE"
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/embedding.cypher
```

<!-- output: j07-embedding -->
```text
chunk, model, dimensions, first_values
"VENDOR-REVIEW@1:c009", "hashing-256", 256, [0.079, 0.079, -0.159, 0.0, 0.0, 0.0]
```

A keyword search, straight on the full-text index (`examples/one-pdf/queries/keyword.cypher`), and a hybrid search
(keyword and vector joined by rank fusion) for `renewal notice`:

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/keyword.cypher
```

<!-- output: j07-keyword -->
```text
chunk, score, text
"VENDOR-REVIEW@1:c010", 0.71, "Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT

Re"
"VENDOR-REVIEW@1:c004", 0.45, "Table 1. Spend and risk by vendor.

Orion Ltd carries the highest risk"
"VENDOR-REVIEW@1:c009", 0.28, "Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 1"
```

```bash
./run.sh docs search "renewal notice" --mode hybrid --limit 3
```

<!-- output: j07-search -->
```text
3 result(s) for 'renewal notice' (hybrid)
1. VENDOR-REVIEW@1 p.4  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 4)>  score 0.0328
   found by: vector #1, keyword #1
   Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. 
2. VENDOR-REVIEW@1 p.1  <Vendor Review > Vendor risk review > 2. Spend by vendor (page 1)>  score 0.0323
   found by: vector #2, keyword #2
   Table 1. Spend and risk by vendor.  Orion Ltd carries the highest risk because it is a single source for sensors.¹ The n
3. VENDOR-REVIEW@1 p.3  <Vendor Review > Vendor risk review > 5. Terms in two columns (page 3)>  score 0.0317
   found by: vector #3, keyword #3
   Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: Pri
```

The first hit comes from the scanned page: OCR text is searchable like any other text. Asking a question shows it with a
citation (the answer text is the best chunk's sentence, and the source line gives the document, page, section and box):

```bash
./run.sh docs ask "How many days before expiry must renewal notice be given?"
```

<!-- output: j07-ask-scan -->
```text
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Renewal notice must be given 90 days before expiry. [E1]

Sources:
  [E1] Vendor Review 1, page 4, 5. Terms in two columns (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2))
```

```bash
./run.sh docs ask "Which vendor carries the highest risk?"
```

<!-- output: j07-ask-table -->
```text
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Orion Ltd carries the highest risk because it is a single source for sensors.¹ The notice terms are in the supply agreement [E1]

Sources:
  [E1] Vendor Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.4, 0.3, 0.4))
```

The first answer comes from the scan on page 4 (the section it is filed under is the one above it). The second repeats the
footnote marker `¹` from the PDF text, because the reader keeps the text as it finds it.

## One trace for each content type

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

### Heading and section

Shown in [step 3](#step-3-chunk-and-load-the-document-graph): the heading is a `Section` node, and the "where am I" line of
every chunk below it carries the heading path.

### Paragraph

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-paragraph.cypher
```

<!-- output: j08-paragraph -->
```text
section, chunk, page, box, text
"Vendor risk review", "VENDOR-REVIEW@1:c001", 1, [0.0524, 0.0952, 0.8072, 0.1083], "This review covers the three vendors under the supply agreement. Spend is in USD millions."
```

The `box` is the place on page 1 (left, top, right, bottom as shares of the page). No entity was found: the sentence names
no organization, product, amount or person.

### List

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-list.cypher
```

<!-- output: j08-list -->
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

### Table

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-table.cypher
```

<!-- output: j08-table -->
```text
section, table, page, box, summary_chunk, entities, rows
"2. Spend by vendor", "VENDOR-REVIEW@1:a1", 1, [0.0524, 0.2564, 0.7967, 0.3479], "VENDOR-REVIEW@1:c003", ["Globex", "ABC Ltd", "Orion Ltd"], "{\"rows\": [[\"Vendor\", \"Region\", \"Spend\", \"Risk\"], [\"ABC Ltd\", \"EU\", \"4.5\", \"Low\"], [\"Globex\", \"US\", \"3.0\", \"Medium\"], [\"Orion Ltd\", \"APAC\", \"1.2\", \"High\"]]}"
```

The `Table` node keeps the rows as data (`rows`), and the summary chunk `c003` carries them as text for search. The three
organizations in the table are the same entities as in the list. The risk and spend values (Low, Medium, High, 4.5) are
in the rows but are not entities: the ontology has no class for them.

### Figure and caption

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-figure.cypher
```

<!-- output: j08-figure -->
```text
section, figure, page, box, quality, data, summary_chunk
"3. Spend by region", "VENDOR-REVIEW@1:a2", 2, [0.1429, 0.1683, 0.619, 0.3788], 1.0, "{\"caption\": \"Chart read from the picture by pairing printed numbers with their labels; check against the image.\", \"points\": [[\"EU\", 4.5], [\"US\", 3.0], [\"APAC\", 1.2]]}", "VENDOR-REVIEW@1:c006"
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-caption.cypher
```

<!-- output: j08-caption -->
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

### Footnote

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-footnote-text.cypher
```

<!-- output: j08-footnote-text -->
```text
chunk, page, text
"VENDOR-REVIEW@1:c004", 1, "Table 1. Spend and risk by vendor.

Orion Ltd carries the highest risk because it is a single source for sensors.¹ The notice terms are in the supply agreement

¹ Orion Ltd is written Orion Limited in older contracts."
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-footnote.cypher
```

<!-- output: j08-footnote -->
```text
mention, entity, merged_into, same_as, layer, confidence
"Orion Limited", "Orion Limited", "organization:orion-ltd", "Orion Ltd", 4, 1.0
"Orion Ltd", "Orion Ltd", "", NULL, NULL, NULL
```

The footnote is not a node of its own. It was read as a paragraph at the bottom of page 1 and joined the chunk of the
text above it, with the marker `¹` still in the text. It is still useful: it says "Orion Ltd is written Orion Limited in
older contracts", so the mention `Orion Limited` was found, and entity resolution merged it into `Orion Ltd` (layer 4,
confidence 1.0).

### Two columns

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-columns-text.cypher
```

<!-- output: j08-columns-text -->
```text
text
"Orion Ltd supplies Sensor-Y for the Rotterdam site. Orders above USD 10,000 need approval from Procurement. Contact: Priya Nair. Deliveries arrive on Tuesday and Friday. Damaged goods are reported within five days. Spare sensors are held at the site. ABC Ltd supplies Widget-X in the EU region. Either party may end the agreement with 90 days written notice. Personal data is handled under GDPR. Prices are fixed for one year. Invoices are paid within thirty days. Disputes go to the buyer first."
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-columns.cypher
```

<!-- output: j08-columns -->
```text
chunk, page, type, entity
"VENDOR-REVIEW@1:c009", 3, "Amount", "USD 10,000"
"VENDOR-REVIEW@1:c009", 3, "Location", "EU"
"VENDOR-REVIEW@1:c009", 3, "Location", "Rotterdam site"
"VENDOR-REVIEW@1:c009", 3, "Obligation", "90 days written notice"
"VENDOR-REVIEW@1:c009", 3, "Organization", "ABC Ltd"
"VENDOR-REVIEW@1:c009", 3, "Organization", "Orion Ltd"
"VENDOR-REVIEW@1:c009", 3, "Person", "Priya Nair"
"VENDOR-REVIEW@1:c009", 3, "Product", "Sensor-Y"
"VENDOR-REVIEW@1:c009", 3, "Product", "Widget-X"
"VENDOR-REVIEW@1:c009", 3, "Regulation", "GDPR"
```

The left column comes first and the right column second, so "ABC Ltd supplies Widget-X in the EU region" is read as one
sentence, not mixed with the left column. That is why `ABC Ltd` is linked to `Widget-X` and not to `Sensor-Y`. All ten
entities of the page (a person, a regulation, an amount, two locations, an obligation, two organizations, two products)
come from this one chunk. `Rotterdam site` is stored as the location, including the word `site`, because the rule that
finds it matches "for the X site".

### The scanned page

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-scan.cypher
```

<!-- output: j08-scan -->
```text
chunk, page, text, mentions
"VENDOR-REVIEW@1:c010", 4, "Disputes go to the buyer first. ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year.", 0
```

The OCR text is in the graph and is searchable (see the first hit above), but it produced no entity: the rule for
obligations looks for "N days written notice", and the scan says "90 days before expiry". The first line of the chunk,
"Disputes go to the buyer first.", is the end of page 3's text carried over as a one-sentence overlap.

### Equation

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/trace-equation.cypher
```

<!-- output: j08-equation -->
```text
chunk, page, text, mentions
"VENDOR-REVIEW@1:c008", 2, "Each vendor gets a score from spend and incidents.

score = 0.6 * spend + 0.4 * incidents

1.2", 0
```

The equation is searchable text and nothing more. The stray `1.2` at the end is the last number of the vector chart
(Figure 2), which the reader ordered after the equation.

## How the graph is presented and visualized

The graph is in Neo4j, and Neo4j Browser is the viewer. Start it with `./run.sh up` and open
<http://localhost:17474> (user `neo4j`, password `kgpoc-local-only`; the password is for this local container only). Paste
a query from `examples/one-pdf/queries/` and press run. The three pictures below are screenshots of the real Browser,
each from the query named under it. `scripts/capture_one_pdf_browser.py` takes them from the live database.

### The document: sections, chunks, the table and the figure

<p align="center">
  <img src="images/one-pdf/one-pdf-lexical.png" alt="Neo4j Browser showing the document node in the middle, joined to six section nodes, which are joined to ten chunk nodes, one table node and one figure node. The results panel counts 19 nodes and 18 relationships." width="900">
</p>

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-lexical.cypher
```

Query `examples/one-pdf/queries/view-lexical.cypher`: the document at the centre, its six sections around it, and the
chunks, the table and the figure on the sections they belong to. This is the map of the file.

### From the document down to the entities

<p align="center">
  <img src="images/one-pdf/one-pdf-entities-in-chunks.png" alt="Neo4j Browser showing the document node joined to sections, then chunks, then small mention nodes, then purple entity nodes such as Orion Ltd, ABC Ltd, Widget-X, Priya Nair, GDPR and USD 10,000. The results panel counts 44 nodes and 49 relationships." width="900">
</p>

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-entities-in-chunks.cypher
```

Query `examples/one-pdf/queries/view-entities-in-chunks.cypher`: the path from the document to each entity it mentions,
through the section, the chunk and the mention. Reading it from an entity back to the document is how a fact is traced to
its page. Only four chunks have entities (`c002`, `c003`, `c004` and `c009`), so only they appear.

### The entity network

<p align="center">
  <img src="images/one-pdf/one-pdf-entity-network.png" alt="Neo4j Browser showing nine purple entity nodes. Orion Limited points to Orion Ltd, which supplies Sensor-Y and sensors. ABC Ltd supplies bearings and Widget-X. Globex supplies seals. The results panel counts nine nodes and six relationships." width="900">
</p>

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/one-pdf/queries/view-entity-network.cypher
```

Query `examples/one-pdf/queries/view-entity-network.cypher`: only the entities and the relations between them. Three
suppliers with what they supply, and the merge `Orion Limited` to `Orion Ltd` (`SAME_AS`).

### Tables and raw rows

Every Browser result also has a Table tab and a Raw tab for the same query, and `cypher-shell` prints the same rows in a
terminal, which is how the outputs on this page were captured. To see one fact traced end to end, run a trace query
above in Browser and use the Graph tab.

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

- The extractor is rule based and offline. It finds what its rules describe (companies with a legal suffix, "X supplies
  Y", amounts, a few regulations, notice periods) and misses the rest, as the scanned page shows. A model-based extractor
  can replace it through the same interface; none is bundled.
- The embedder is a hashing stand-in: it matches words, not meaning.
- No ClamAV is installed here, so the malware scan is the local signature check.
- Personal data masking and access control are outside this page. The access rules of the file are stored and not enforced.
- One PDF has no cross-document links, so there is nothing to join to. The entity graph of several documents is in the
  [flow guides](flow/05-graph-building.md).

## Run it yourself

The whole page can be re-created from a clean database with one command. It resets the demo data, loads this one PDF and
leaves Neo4j running:

```bash
./scripts/capture_one_pdf.sh
```

Or step by step, with Neo4j up:

```bash
./run.sh up
./run.sh docs ingest examples/one-pdf/input
./run.sh docs graph build
./run.sh docs index
./run.sh docs ask "How many days before expiry must renewal notice be given?"
```

To get the normal demo back afterwards: `./run.sh reset && ./run.sh up && ./run.sh demo`.
