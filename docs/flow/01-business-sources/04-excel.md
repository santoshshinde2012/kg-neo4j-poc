# Business sources: Excel

Step 4 of 7 in [Business sources](../01-business-sources.md), part 1 of 7 in the [document flow](../README.md). Previous: [Business sources: DOCX, DOC](03-docx-doc.md). Next: [Business sources: Text](05-text.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-business-sources-excel-dark.svg">
    <img src="../../images/step-business-sources-excel-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Business sources stage, step 4 of 7: Excel." width="760">
  </picture>
</p>

A workbook is a set of sheets. Each sheet becomes a table so a number is read from its cell, formulas keep their last calculated value, and anything hidden is kept but marked.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `data/docint/types/vendor-spend.xlsx`: two sheets, a formula, a hidden row, a hidden sheet, a cell comment, a chart and a logo

The raw view: the strings stored in the workbook, with no sheet or cell structure:

<!-- output: t1-xlsx-in -->
```text
data/docint/types/vendor-spend.xlsx  (3,145 bytes)
  a zip container with 10 parts, for example: xl/workbook.xml, xl/_rels/workbook.xml.rels, xl/sharedStrings.xml, xl/worksheets/sheet1.xml
  raw text runs (6):
  | Vendor
  | Spend
  | ABC Ltd
  | Globex
  | Total
  | Internal only
```

## Command

```bash
uv run python scripts/flow_probe.py peek data/docint/types/vendor-spend.xlsx
uv run python scripts/flow_probe.py source data/docint/types/vendor-spend.xlsx
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-spend.xlsx
```

## Output

The reader and the kinds of block found:

<!-- output: s1-excel-out -->
```text
data/docint/types/vendor-spend.xlsx
  true type: xlsx   reader: xlsx   blocks: 8 (comment 1, figure 2, heading 2, table 3)
```

One table per sheet, plus comments and figures. A block marked `hidden` is kept and flagged:

<!-- output: t1-xlsx-out -->
```text
{"kind": "heading", "page": 1, "level": 1, "text": "Sheet: Spend", "parser": "xlsx"}
{"kind": "table", "page": 1, "text": "Vendor | Spend\nABC Ltd | 10\nGlobex | 5.5\nTotal | 15.5", "rows": [["Vendor", "Spend"], ["ABC Ltd", "10"], ["Globex", "5.5"], ["Total", "15.5"]], "caption": "1 formula cell(s) kept with their last calculated values", "parser": "xlsx"}
{"kind": "table", "page": 1, "text": "Vendor | Spend\nInternal only | 99", "rows": [["Vendor", "Spend"], ["Internal only", "99"]], "hidden": true, "parser": "xlsx"}
{"kind": "comment", "page": 1, "text": "Comment on B2: Confirmed by finance", "hidden": true, "parser": "xlsx"}
{"kind": "figure", "page": 1, "text": "", "points": [["ABC Ltd", 10.0], ["Globex", 5.5]], "caption": "Line chart titled 'Spend' with 1 series.", "parser": "xlsx-chart"}
{"kind": "figure", "page": 1, "text": "", "caption": "Picture: Company logo", "parser": "xlsx"}
{"kind": "heading", "page": 1, "level": 1, "text": "Sheet: Notes", "hidden": true, "parser": "xlsx"}
{"kind": "table", "page": 1, "text": "Secret\nhidden value", "rows": [["Secret"], ["hidden value"]], "hidden": true, "parser": "xlsx"}
```

## In the graph

Not applicable: The step reads one file and holds its result in memory; nothing is written to Neo4j.

## What to notice

- `Total | 15.5` is a formula; the caption says the last calculated value was kept and no formula was run.
- The row `Internal only | 99` and the whole `Notes` sheet are `hidden`. They are stored, and an answer can leave them out.
- The cell comment `Confirmed by finance` is its own block, and the chart carries its data points.

## Limits

- A legacy `.xls` needs LibreOffice, which is not installed here (fake runner test only).
- Formulas are not recalculated; a stale cached value in the file is read as it is.

## Proof

- Code: `src/kg_poc/docint/readers/xlsx.py`
- Test: `tests/unit/test_docint_office_readers.py`

Back to the stage guide: [Business sources](../01-business-sources.md). All steps: [the document flow](../README.md).
