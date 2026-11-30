# Content extraction: Images

Step 4 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Content extraction: Forms](03-forms.md). Next: [Content extraction: Charts](05-charts.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-images-dark.svg">
    <img src="../../images/step-content-extraction-images-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 4 of 7: Images." width="760">
  </picture>
</p>

A picture is found with its box on the page. A picture that holds a chart goes to the chart reader and one that holds text goes to OCR. A picture with nothing to read is kept as a figure and marked, never silently dropped.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `data/docint/types/spend-chart.png`: a stand-alone bar chart picture
- `data/docint/types/vendor-spend.xlsx`: a workbook with a logo picture

## Command

```bash
uv run python scripts/flow_probe.py source data/docint/types/spend-chart.png
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-spend.xlsx --kinds figure
```

## Output

A stand-alone image file: one figure block from the image reader:

<!-- output: s3-images-out -->
```text
data/docint/types/spend-chart.png
  true type: png   reader: image   blocks: 1 (figure 1)
```

Pictures inside a workbook: the logo is a figure with only its alt text, and the chart has data:

<!-- output: t3-xlsx-figures-out -->
```text
{"kind": "figure", "page": 1, "text": "", "points": [["ABC Ltd", 10.0], ["Globex", 5.5]], "caption": "Line chart titled 'Spend' with 1 series.", "parser": "xlsx-chart"}
{"kind": "figure", "page": 1, "text": "", "caption": "Picture: Company logo", "parser": "xlsx"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- `Picture: Company logo` is a figure with a caption and nothing else: there was nothing to read, and it is still counted.
- The standalone chart goes on to the chart reader, which is the next step.

## Limits

- A photograph is not described: without a vision model a picture with no printed text stays a caption only.

## Proof

- Code: `src/kg_poc/docint/pictures.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
