# Content extraction: OCR

Step 6 of 7 in [Content extraction](../03-content-extraction.md), part 3 of 7 in the [document flow](../README.md). Previous: [Content extraction: Charts](05-charts.md). Next: [Content extraction: Tables](07-tables.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-content-extraction-ocr-dark.svg">
    <img src="../../images/step-content-extraction-ocr-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Content extraction stage, step 6 of 7: OCR." width="760">
  </picture>
</p>

A page that is a picture of text, a scan, has no text layer. An OCR engine reads it and every line keeps its confidence, so a later answer can warn about a weak read. On a Mac the engine is Apple Vision; elsewhere Tesseract.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/vendor-risk-review.pdf`: page 3 is a scanned addendum with no text layer

The raw view: page 3 has 0 characters of text and 1 picture:

<!-- output: t3-scan-in -->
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
uv run python scripts/flow_probe.py ocr examples/flow/input/vendor-risk-review.pdf
```

## Output

The engine in use and the two paragraphs it read from page 3:

<!-- output: s3-ocr-out -->
```text
OCR engine (KG_OCR=auto): AppleVisionOcr
{"kind": "paragraph", "page": 3, "box": [0.09, 0.13, 0.71, 0.15], "text": "ADDENDUM 3 TO THE SUPPLY AGREEMENT", "ocr_confidence": 1.0, "parser": "picture-scan"}
{"kind": "paragraph", "page": 3, "box": [0.09, 0.18, 0.82, 0.25], "text": "Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year.", "ocr_confidence": 1.0, "parser": "picture-scan"}
```

## In the graph

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.

## What to notice

- `parser: picture-scan` marks text that came from OCR, with `ocr_confidence` for each line.
- The scan is slightly rotated and noisy on purpose, and it was read cleanly.
- These lines later answer the question about the renewal notice (see the use-and-operate stage).

## Limits

- Tesseract is not installed here, so only Apple Vision ran.
- Handwriting is not verified: there is no handwritten sample, and no result is claimed for one.

## Proof

- Code: `src/kg_poc/docint/ocr/ports.py`, `src/kg_poc/adapters/docint/apple_vision.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Content extraction](../03-content-extraction.md). All steps: [the document flow](../README.md).
