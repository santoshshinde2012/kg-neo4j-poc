# Content extraction: Tables

Step 7 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Content extraction: OCR](06-ocr.md). Next: [Understanding: Vision model](../04-understanding/01-vision-model.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-tables-dark.svg">
    <img src="../../images/step-content-extraction-tables-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 7 of 7: Tables." width="760">
  </picture>
</p>

A table is detected from aligned columns and kept whole, with its header row, so a number is read from its cell and not from a sentence.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/steps/page-features.pdf`: a three-row table of vendor, region, spend and risk

The PDF page, raw: the table is only aligned text, with no ruled lines in the file:

<!-- output: t3-features-in -->
```text
examples/flow/steps/page-features.pdf  (10,525 bytes)
  page 1: 172 characters of text, 1 picture(s), form fields: ['vendor_name', 'reviewed']
  | Vendor scoring page
  | Each vendor gets a score from spend and incidents.
  | score = 0.6 * spend + 0.4 * incidents
  | Vendor Region Spend Risk
  | ABC Ltd EU 4.5 Low
  | Orion APAC 1.2 High
```

## Command

```bash
uv run python scripts/flow_probe.py peek examples/flow/steps/page-features.pdf
uv run python scripts/flow_probe.py blocks examples/flow/steps/page-features.pdf --kinds table
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds table
```

## Output

The table as a block, as text and as rows:

<!-- output: t3-tables-out -->
```text
{"kind": "table", "page": 1, "box": [0.05, 0.13, 0.77, 0.2], "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nOrion | APAC | 1.2 | High", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Orion", "APAC", "1.2", "High"]], "parser": "pdf-table"}
```

A larger table, from page 1 of the thread's PDF:

<!-- output: s3-tables-out -->
```text
{"kind": "table", "page": 1, "box": [0.05, 0.26, 0.8, 0.35], "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nGlobex | US | 3.0 | Medium\nOrion | APAC | 1.2 | High", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Globex", "US", "3.0", "Medium"], ["Orion", "APAC", "1.2", "High"]], "parser": "pdf-table"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- `rows` keep the cells apart, so `Orion | APAC | 1.2 | High` is one row, not a sentence.
- The box lets an answer point to the table's place on the page.
- Downstream, a table becomes a short summary chunk for search and stays whole for exact answers.

## Limits

- A table drawn only with ruled lines and no aligned text is not detected.

## Proof

- Code: `src/kg_poc/docint/pdf/tables.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
