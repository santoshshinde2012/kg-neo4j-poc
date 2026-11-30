# Content extraction: Equations

Step 2 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Content extraction: Text and layout](01-text-and-layout.md). Next: [Content extraction: Forms](03-forms.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-equations-dark.svg">
    <img src="../../images/step-content-extraction-equations-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 2 of 7: Equations." width="760">
  </picture>
</p>

An equation is kept whole as an `equation` block, so a formula is not chopped into words. The readers for Word, PowerPoint, HTML and Markdown do this. A PDF does not: its equation is just text drawn on the page.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/steps/page-features.pdf`: the equation `score = 0.6 * spend + 0.4 * incidents` drawn as a line of text
- `data/docint/types/risk-scoring.md`: the same equation written in Markdown

The PDF page, raw: the equation is the third line of plain text:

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

The Markdown note with its `$$` equation:

<!-- output: s3-equations-in -->
```text
data/docint/types/risk-scoring.md  (145 bytes, sha256 5dc549c50a37)
  | # Risk scoring
  | 
  | Each vendor gets a score from spend and incidents.
  | 
  | $$
  | score = 0.6 * spend + 0.4 * incidents
  | $$
  | 
  | A score above 7 means a review.
```

## Command

```bash
uv run python scripts/flow_probe.py peek examples/flow/steps/page-features.pdf
uv run python scripts/flow_probe.py describe data/docint/types/risk-scoring.md
uv run python scripts/flow_probe.py blocks data/docint/types/risk-scoring.md --kinds equation
uv run python scripts/flow_probe.py blocks examples/flow/steps/page-features.pdf --kinds equation,paragraph --page 1
```

## Output

Markdown: the equation as its own block:

<!-- output: s3-equations-out -->
```text
{"kind": "equation", "page": 1, "text": "score = 0.6 * spend + 0.4 * incidents", "parser": "markdown"}
```

PDF: the same equation. There is no `equation` block, only a paragraph:

<!-- output: t3-equation-out -->
```text
{"kind": "paragraph", "page": 1, "box": [0.05, 0.07, 0.48, 0.08], "text": "Each vendor gets a score from spend and incidents.", "parser": "pdf"}
{"kind": "paragraph", "page": 1, "box": [0.05, 0.1, 0.35, 0.11], "text": "score = 0.6 * spend + 0.4 * incidents", "parser": "pdf"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- Markdown, Word, HTML (MathML) and PowerPoint give `kind: equation`; the PDF gives `kind: paragraph`.
- The paragraph still holds the right characters, so search and answers can use it as text. It just is not marked as a formula.

## Limits

- PDF equations are not detected or typeset-aware: no LaTeX, no symbols stacked above each other, no fractions. A math OCR model would be the next step.

## Proof

- Code: `src/kg_poc/docint/readers/markdown.py`, `src/kg_poc/docint/readers/docx.py`, `src/kg_poc/docint/readers/html.py`, `src/kg_poc/docint/readers/pptx.py`
- Test: `tests/unit/test_docint_stages.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
