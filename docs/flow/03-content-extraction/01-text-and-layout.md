# Content extraction: Text and layout

Step 1 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Intake: Capture ACL](../02-intake/03-capture-acl.md). Next: [Content extraction: Equations](02-equations.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-text-and-layout-dark.svg">
    <img src="../../images/step-content-extraction-text-and-layout-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 1 of 7: Text and layout." width="760">
  </picture>
</p>

Text comes out with its structure: headings by font size, lists, and the repeated header and footer set apart as metadata. This page uses one small PDF page that also holds an equation, a table, a chart and form fields.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/steps/page-features.pdf`: one page with a heading, a sentence, an equation line, a table, a chart picture and two form fields

The raw view of the page: what a plain text extractor would give:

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
uv run python scripts/flow_probe.py blocks examples/flow/steps/page-features.pdf --kinds heading,paragraph
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds heading,paragraph,list,header,footer --page 1
```

## Output

The heading and paragraphs as blocks, each with its box on the page:

<!-- output: t3-layout-out -->
```text
{"kind": "heading", "page": 1, "level": 1, "box": [0.05, 0.04, 0.35, 0.06], "text": "Vendor scoring page", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.07, 0.48, 0.08], "text": "Each vendor gets a score from spend and incidents.", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.1, 0.35, 0.11], "text": "score = 0.6 * spend + 0.4 * incidents", "parser": "pdf"}
```

The same step on page 1 of the thread's PDF, which also has a running header and footer:

<!-- output: s3-layout-out -->
```text
{"kind": "heading", "page": 1, "level": 1, "box": [0.05, 0.06, 0.35, 0.08], "text": "Vendor risk review", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.1, 0.81, 0.11], "text": "This review covers the three vendors under the supply agreement. Spend is in USD millions.", "parser": "pdf"}
{"kind": "heading", "page": 1, "level": 2, "box": [0.05, 0.12, 0.27, 0.14], "text": "1. Vendors in scope", "parser": "pdf"}
{"kind": "list", "page": 1, "box": [0.05, 0.15, 0.28, 0.21], "text": "- ABC Ltd supplies bearings\n- Globex supplies seals\n- Orion supplies sensors", "parser": "pdf"}
{"kind": "heading", "page": 1, "level": 2, "box": [0.05, 0.23, 0.27, 0.24], "text": "2. Spend by vendor", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.37, 0.63, 0.38], "text": "Orion carries the highest risk because it is a single source for sensors.", "parser": "pdf"}
{"kind": "header", "page": 1, "box": [0.05, 0.04, 0.2, 0.05], "text": "ACME Vendor Review", "parser": "pdf"}
{"kind": "footer", "page": 1, "box": [0.05, 0.96, 0.19, 0.97], "text": "Confidential - Page 1", "parser": "pdf"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- The title is a level 1 heading because of its font size, not because of a word in it.
- In the thread's PDF, `ACME Vendor Review` and `Confidential - Page 1` are `header` and `footer` blocks, kept apart from the body.
- The equation line shows up here as a paragraph. That is the honest result for a PDF; see the next step.

## Limits

- Two columns are read one after the other (tested with `data/docint/types/two-column-notice.pdf`); a layout with more columns is not tested.

## Proof

- Code: `src/kg_poc/docint/pdf/text.py`, `src/kg_poc/docint/pdf/furniture.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
