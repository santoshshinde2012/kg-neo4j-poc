# Business sources: PPT

Step 1 of 7 in [Business sources](../01-business-sources.md), part 1 of 7 in the [document flow](../README.md). Previous: [the document flow overview](../README.md). Next: [Business sources: PDF](02-pdf.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-business-sources-ppt-dark.svg">
    <img src="../../images/step-business-sources-ppt-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Business sources stage, step 1 of 7: PPT." width="760">
  </picture>
</p>

A PowerPoint deck is read slide by slide. A title becomes a heading, bullets a list, a table its rows, a native chart its data points, and the speaker notes are kept as notes, so the deck's second voice is not lost.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `data/docint/types/vendor-review.pptx`: two slides: a title, bullets, a table, a pie chart, a picture, a diagram and notes

The file before any reader touches it: a zip container, and the raw text runs inside the slides:

<!-- output: t1-ppt-in -->
```text
data/docint/types/vendor-review.pptx  (2,968 bytes)
  a zip container with 8 parts, for example: ppt/presentation.xml, ppt/_rels/presentation.xml.rels, ppt/slides/slide1.xml, ppt/slides/slide2.xml
  raw text runs (8):
  | Vendor review
  | Renewal in March
  | Spend up 12 percent
  | Vendor
  | Spend
  | ABC
  | 10
  | Backup slide
```

## Command

```bash
uv run python scripts/flow_probe.py peek data/docint/types/vendor-review.pptx
uv run python scripts/flow_probe.py source data/docint/types/vendor-review.pptx
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-review.pptx
```

## Output

The reader chosen from the content, and the kinds of block found:

<!-- output: s1-ppt-out -->
```text
data/docint/types/vendor-review.pptx
  true type: pptx   reader: pptx   blocks: 8 (figure 3, heading 1, list 1, note 1, paragraph 1, table 1)
```

The blocks themselves, one JSON line each, with the page (slide) and, where known, the box:

<!-- output: t1-ppt-out -->
```text
{"kind": "heading", "page": 1, "level": 1, "text": "Vendor review", "parser": "pptx"}
{"kind": "figure", "page": 1, "text": "", "caption": "Picture: Org chart of the procurement team", "parser": "pptx"}
{"kind": "list", "page": 1, "box": [0.0, 0.2, 0.5, 0.4], "text": "- Renewal in March\n- Spend up 12 percent", "parser": "pptx"}
{"kind": "figure", "page": 1, "box": [0.49, 0.2, 0.93, 0.57], "text": "", "points": [["ABC", 10.0], ["Globex", 5.0]], "caption": "Pie chart titled 'Spend by vendor' with 1 series.", "parser": "pptx-chart"}
{"kind": "table", "page": 1, "box": [0.0, 0.44, 0.44, 0.55], "text": "Vendor | Spend\nABC | 10", "rows": [["Vendor", "Spend"], ["ABC", "10"]], "parser": "pptx"}
{"kind": "figure", "page": 1, "box": [0.0, 0.73, 0.44, 0.87], "text": "", "caption": "Diagram with the text: Request; Approve; Pay", "parser": "pptx"}
{"kind": "note", "page": 1, "text": "Speaker notes: Mention the penalty clause", "hidden": true, "parser": "pptx"}
{"kind": "paragraph", "page": 2, "text": "Backup slide", "hidden": true, "parser": "pptx"}
```

## In the graph

Not applicable: The step reads one file and holds its result in memory; nothing is written to Neo4j.

## What to notice

- The raw view has 8 loose strings. The reader turns them, and the chart, picture and notes that have no text run, into 8 typed blocks of 6 kinds.
- The pie chart comes from the chart's own data (`pptx-chart`), so its numbers are exact, not read from a picture.
- The org chart and the diagram are figures with a caption taken from the slide; the speaker notes are kept as a `note` block.
- Slide 2 is page 2, so an answer can say which slide it used.

## Limits

- A legacy `.ppt` needs LibreOffice, which is not installed here; that path is tested with a fake runner only.
- A picture is kept as a figure with the description the author gave it. Text drawn inside a picture is not read by this reader.

## Proof

- Code: `src/kg_poc/docint/readers/pptx.py`
- Test: `tests/unit/test_docint_office_readers.py`

Back to the stage guide: [Business sources](../01-business-sources.md). All steps: [the document flow](../README.md).
