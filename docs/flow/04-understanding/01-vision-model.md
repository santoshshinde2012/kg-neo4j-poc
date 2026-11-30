# Understanding: Vision model

Step 1 of 4 in [Understanding](../04-understanding.md), part 4 of 7 in the [document flow](../README.md). Previous: [Content extraction: Tables](../03-content-extraction/07-tables.md). Next: [Understanding: Unified doc model](02-unified-doc-model.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-understanding-vision-model-dark.svg">
    <img src="../../images/step-understanding-vision-model-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Understanding stage, step 1 of 4: Vision model." width="760">
  </picture>
</p>

A vision model, when one is set, describes pictures that OCR cannot. None is configured here, so the chart reader falls back to pairing printed numbers with labels. This step shows which readers are active.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/vendor-risk-review.pdf`: page 2 holds the chart picture

The figure block from the extraction stage:

<!-- output: s3-charts-out -->
```text
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

## Command

```bash
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds figure
uv run python scripts/flow_probe.py vision examples/flow/input/vendor-risk-review.pdf
```

## Output

The vision setting, the chart readers in order, the OCR engine, and the result:

<!-- output: s4-vision-out -->
```text
vision model (KG_VISION_MODEL): not set
chart readers, in order: OcrPairedChart
OCR engine (KG_OCR=auto): AppleVisionOcr
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

## In the graph

Not applicable: The vision model reads a picture and returns text in memory; the text is stored later in a Figure node, which the view of the unified document model shows.

## What to notice

- `vision model (KG_VISION_MODEL): not set` is the plain truth: no vision model ran for this guide.
- The readers are tried in the order listed; today the only one active is the number-pairing reader.

## Limits

- There is no real vision model in this run. The Ollama path is tested with a fake HTTP post only.
- Photographs, diagrams without printed numbers and vector charts therefore stay captions or figures with no data.
- Set `KG_VISION_MODEL` to try one; see [configuration](../../configuration.md) and [production readiness](../../production-readiness.md).

## Proof

- Code: `src/kg_poc/adapters/docint/ollama_chart.py`, `src/kg_poc/docint/charts/chain.py`
- Test: `tests/unit/test_docint_pdf.py`

Back to the stage guide: [Understanding](../04-understanding.md). All steps: [the document flow](../README.md).
