# Content extraction: Charts

Step 5 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Content extraction: Images](04-images.md). Next: [Content extraction: OCR](06-ocr.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-charts-dark.svg">
    <img src="../../images/step-content-extraction-charts-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 5 of 7: Charts." width="760">
  </picture>
</p>

A chart picture is read by pairing the numbers printed on it with their labels. The points are kept with a caption that says how they were read, so a person knows to check the picture. A native chart in Office files needs no reading: its data is stored in the file.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/steps/page-features.pdf`: a bar chart picture of spend by region on the same page as the table and the form

The PDF page, raw: one picture on the page, and its text layer says nothing about the bars:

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
uv run python scripts/flow_probe.py blocks examples/flow/steps/page-features.pdf --kinds figure
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds figure
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-spend.xlsx --kinds figure
```

## Output

The figure block: its box, three data points and the caption:

<!-- output: t3-figure-out -->
```text
{"kind": "figure", "page": 1, "box": [0.14, 0.27, 0.62, 0.48], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

The same on page 2 of the thread's PDF:

<!-- output: s3-charts-out -->
```text
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

A native chart in a workbook: exact points from the chart's own data, no reading needed:

<!-- output: t3-xlsx-figures-out -->
```text
{"kind": "figure", "page": 1, "text": "", "points": [["ABC Ltd", 10.0], ["Globex", 5.5]], "caption": "Line chart titled 'Spend' with 1 series.", "parser": "xlsx-chart"}
{"kind": "figure", "page": 1, "text": "", "caption": "Picture: Company logo", "parser": "xlsx"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- `parser: picture` points were read from the picture; `xlsx-chart` points are exact. The parser tells you which.
- The caption says `check against the image` on purpose.
- `ocr_confidence` is how sure the OCR was about the printed numbers it paired.

## Limits

- Charts drawn as vector graphics are not read as charts, and a value that is not printed on the picture cannot be recovered.
- A real vision model would read more kinds of chart; see the [vision model step](../04-understanding/01-vision-model.md).

## Proof

- Code: `src/kg_poc/docint/charts/chain.py`, `src/kg_poc/docint/charts/ocr_paired.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
