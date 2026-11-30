# Content extraction: Forms

Step 3 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Content extraction: Equations](02-equations.md). Next: [Content extraction: Images](04-images.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-forms-dark.svg">
    <img src="../../images/step-content-extraction-forms-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 3 of 7: Forms." width="760">
  </picture>
</p>

A fillable PDF form keeps its fields as data: the name of each field and what is in it, so `insured: checked` can be answered and not lost as drawing.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/steps/page-features.pdf`: two fields: a text field `vendor_name` and a checkbox `reviewed`

The raw view lists the field names on the page:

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
uv run python scripts/flow_probe.py blocks examples/flow/steps/page-features.pdf --kinds form_field
```

## Output

One `form_field` block with the fields and their values:

<!-- output: t3-forms-out -->
```text
{"kind": "form_field", "page": 1, "text": "", "rows": [["vendor_name", "Orion"], ["reviewed", "checked"]], "parser": "pdf-form"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- A text field gives its text, a checked box gives `checked`.
- The block has no box on the page: it comes from the form data, not from the page drawing.

## Limits

- Only fillable (AcroForm) fields are read. A form that is just a picture of boxes is a scan and goes to OCR.

## Proof

- Code: `src/kg_poc/docint/pdf/forms.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
