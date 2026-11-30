# Business sources: PDF

Step 2 of 7 in [Business sources](../01-business-sources.md), part 1 of 7 in the [document flow](../README.md). Previous: [Business sources: PPT](01-ppt.md). Next: [Business sources: DOCX, DOC](03-docx-doc.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-business-sources-pdf-dark.svg">
    <img src="../../images/step-business-sources-pdf-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Business sources stage, step 2 of 7: PDF." width="760">
  </picture>
</p>

A PDF is the hardest source: text, tables, pictures and sometimes only a scan. The PDF reader decides per page what is there and hands each page to the right extractor.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/vendor-risk-review.pdf`: three pages: text, a list and a table; a chart picture; a scanned addendum

The raw view: characters of text, pictures and form fields on each page. Page 3 has no text at all:

<!-- output: t1-pdf-in -->
```text
examples/flow/input/vendor-risk-review.pdf  (62,955 bytes)
  page 1: 425 characters of text, 0 picture(s), form fields: []
  | ACME Vendor Review
  | Vendor risk review
  | This review covers the three vendors under the supply agreement. Spend is in USD millions.
  | 1. Vendors in scope
  | - ABC Ltd supplies bearings
  | - Globex supplies seals
  | - Orion supplies sensors
  | 2. Spend by vendor
  | Vendor Region Spend Risk
  | ABC Ltd EU 4.5 Low
  | Globex US 3.0 Medium
  | Orion APAC 1.2 High
  page 2: 123 characters of text, 1 picture(s), form fields: []
  | ACME Vendor Review
  | 3. Spend by region
  | Figure 1 shows the spend in each region. Europe is the largest.
  | Confidential - Page 2
  page 3: 0 characters of text, 1 picture(s), form fields: []
```

## Command

```bash
uv run python scripts/flow_probe.py peek examples/flow/input/vendor-risk-review.pdf
uv run python scripts/flow_probe.py source examples/flow/input/vendor-risk-review.pdf
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds list,table,figure
```

## Output

What the PDF reader found, in one line:

<!-- output: s1-pdf-out -->
```text
examples/flow/input/vendor-risk-review.pdf
  true type: pdf   reader: pdf   blocks: 14 (figure 1, footer 1, header 1, heading 4, list 1, paragraph 5, table 1)
```

The list, the table and the chart from the pages that have them:

<!-- output: t1-pdf-out -->
```text
{"kind": "list", "page": 1, "box": [0.05, 0.15, 0.28, 0.21], "text": "- ABC Ltd supplies bearings\n- Globex supplies seals\n- Orion supplies sensors", "parser": "pdf"}
{"kind": "table", "page": 1, "box": [0.05, 0.26, 0.8, 0.35], "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nGlobex | US | 3.0 | Medium\nOrion | APAC | 1.2 | High", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Globex", "US", "3.0", "Medium"], ["Orion", "APAC", "1.2", "High"]], "parser": "pdf-table"}
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

## In the graph

Not applicable: The step reads one file and holds its result in memory; nothing is written to Neo4j.

## What to notice

- Page 3 has 0 characters of text and 1 picture: that is the signal to run OCR (step 6 of content extraction).
- The table keeps its header and rows, and its box says where on the page it sits (fractions of the page).
- The chart on page 2 is a picture; its three points were read by pairing printed numbers with labels.

## Limits

- A table drawn only with ruled lines and no aligned text is not detected.
- A chart drawn as vector graphics, and handwriting, are not read. See [document types](../../document-types.md).

## Proof

- Code: `src/kg_poc/docint/pdf/reader.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Business sources](../01-business-sources.md). All steps: [the document flow](../README.md).
