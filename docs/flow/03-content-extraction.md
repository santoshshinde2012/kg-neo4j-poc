# Content extraction

Part 3 of 7 in the [document flow](README.md). Previous: [Intake](02-intake.md). Next: [Understanding](04-understanding.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow-content-extraction-dark.svg">
    <img src="../images/flow-content-extraction-light.svg" alt="Stage diagram: an accepted file is read into typed blocks. The boxes are text and layout, equations, forms, images, charts, OCR and tables, side by side." width="760">
  </picture>
</p>

An accepted file is read by one reader into typed blocks. A block is a heading, paragraph, list, table, figure,
form field, equation, header or footer, with its page, its box (where on the page) and the parser that found it. The seven
boxes work side by side on the same pages: the thread's PDF has text on page 1 with a table, a chart picture on page 2 and
a scanned page 3. The commands below print real blocks as JSON lines.

Every output below was captured from a real run on the sample (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

<!-- stage-facts:begin -->
- **In:** The accepted files.
- **Out:** Typed blocks (text, tables, figures, equations, forms and OCR text), each with a page and a box.
- **Command:** `./run.sh docs ingest <folder>`
<!-- stage-facts:end -->

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Text and layout](03-content-extraction/01-text-and-layout.md) | Text comes out with its structure: headings by font size, lists, and the repeated header and footer set apart as metadata. |
| 2 | [Equations](03-content-extraction/02-equations.md) | An equation is kept whole as an `equation` block, so a formula is not chopped into words. |
| 3 | [Forms](03-content-extraction/03-forms.md) | A fillable PDF form keeps its fields as data: the name of each field and what is in it, so `insured: checked` can be answered and not lost as drawing. |
| 4 | [Images](03-content-extraction/04-images.md) | A picture is found with its box on the page. |
| 5 | [Charts](03-content-extraction/05-charts.md) | A chart picture is read by pairing the numbers printed on it with their labels. |
| 6 | [OCR](03-content-extraction/06-ocr.md) | A page that is a picture of text, a scan, has no text layer. |
| 7 | [Tables](03-content-extraction/07-tables.md) | A table is detected from aligned columns and kept whole, with its header row, so a number is read from its cell and not from a sentence. |
<!-- steps:end -->

## Step 1: Text and layout

Text comes with its structure: headings by font size, lists, and the repeated header and footer separated out as metadata so they never reach an answer.

**Input**

Page 1 of the thread's PDF:

<!-- output: s1-pdf-out -->
```text
examples/flow/input/vendor-risk-review.pdf
  true type: pdf   reader: pdf   blocks: 14 (figure 1, footer 1, header 1, heading 4, list 1, paragraph 5, table 1)
```

**Reproduce**

```bash
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds heading,paragraph,list,header,footer --page 1
```

**Output**

Headings with a level, paragraphs, a list, and the page furniture kept apart:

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

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/pdf/text.py`, `src/kg_poc/docint/pdf/furniture.py`
- Test: `tests/unit/test_docint_pdf.py`

## Step 2: Equations

Equations are kept as equation blocks in Word, PowerPoint, HTML (MathML) and Markdown. They are not extracted from PDF.

**Input**

A Markdown note with an equation:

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

**Reproduce**

```bash
uv run python scripts/flow_probe.py blocks data/docint/types/risk-scoring.md --kinds equation
```

**Output**

The equation as its own block:

<!-- output: s3-equations-out -->
```text
{"kind": "equation", "page": 1, "text": "score = 0.6 * spend + 0.4 * incidents", "parser": "markdown"}
```

> A PDF equation comes out as ordinary text, if at all.

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/readers/markdown.py`, `src/kg_poc/docint/readers/docx.py`, `src/kg_poc/docint/readers/html.py`, `src/kg_poc/docint/readers/pptx.py`
- Test: `tests/unit/test_docint_stages.py`

## Step 3: Forms

Fillable PDF fields become form-field blocks with their names and values.

**Input**

The sample onboarding form (a fillable PDF).

**Reproduce**

```bash
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-form.pdf --kinds form_field
```

**Output**

The fields and their values:

<!-- output: s3-forms-out -->
```text
{"kind": "form_field", "page": 1, "text": "", "rows": [["vendor_name", "ABC Ltd"], ["insured", "checked"]], "parser": "pdf-form"}
```

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/pdf/forms.py`
- Test: `tests/unit/test_docint_pdf.py`

## Step 4: Images

A picture is found with its box on the page. A picture that holds text or a chart is passed on to OCR or the chart reader; a picture with nothing to read is kept as a figure and marked.

**Input**

A stand-alone chart picture:

**Reproduce**

```bash
uv run python scripts/flow_probe.py source data/docint/types/spend-chart.png
```

**Output**

One figure block from the image reader:

<!-- output: s3-images-out -->
```text
data/docint/types/spend-chart.png
  true type: png   reader: image   blocks: 1 (figure 1)
```

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/pictures.py`
- Test: `tests/unit/test_docint_pdf.py`

## Step 5: Charts

A chart picture is read by pairing the numbers printed on it with their labels. The data points are kept with a caption that says how they were read, so a reader knows to check the picture.

**Input**

Page 2 of the thread's PDF holds the chart picture:

<!-- output: s1-pdf-out -->
```text
examples/flow/input/vendor-risk-review.pdf
  true type: pdf   reader: pdf   blocks: 14 (figure 1, footer 1, header 1, heading 4, list 1, paragraph 5, table 1)
```

**Reproduce**

```bash
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds figure
```

**Output**

The figure block: its box, three data points, and the caption:

<!-- output: s3-charts-out -->
```text
{"kind": "figure", "page": 2, "box": [0.14, 0.2, 0.71, 0.45], "text": "", "points": [["EU", 4.5], ["US", 3.0], ["APAC", 1.2]], "caption": "Chart read from the picture by pairing printed numbers with their labels; check against the image.", "ocr_confidence": 1.0, "parser": "picture"}
```

> Charts drawn as vector graphics are not read as charts, and values that are not printed on a picture cannot be recovered.

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/charts/chain.py`, `src/kg_poc/docint/charts/ocr_paired.py`
- Test: `tests/unit/test_docint_pdf.py`

## Step 6: OCR

A page that is a picture of text (a scan) is read by an OCR engine, and each line keeps its confidence so a later answer can warn about a weak read. On a Mac the engine is Apple Vision; elsewhere Tesseract.

**Input**

Page 3 of the thread's PDF is a scanned addendum with no text layer.

**Reproduce**

```bash
uv run python scripts/flow_probe.py ocr examples/flow/input/vendor-risk-review.pdf
```

**Output**

The engine in use and the two lines it read:

<!-- output: s3-ocr-out -->
```text
OCR engine (KG_OCR=auto): AppleVisionOcr
{"kind": "paragraph", "page": 3, "box": [0.09, 0.13, 0.71, 0.15], "text": "ADDENDUM 3 TO THE SUPPLY AGREEMENT", "ocr_confidence": 1.0, "parser": "picture-scan"}
{"kind": "paragraph", "page": 3, "box": [0.09, 0.18, 0.82, 0.25], "text": "Renewal notice must be given 90 days before expiry. Late notice renews the contract for one year.", "ocr_confidence": 1.0, "parser": "picture-scan"}
```

> Tesseract is not installed here, so only Apple Vision was run. Handwriting is not verified.

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/ocr/ports.py`, `src/kg_poc/adapters/docint/apple_vision.py`
- Test: `tests/unit/test_docint_pdf.py`

## Step 7: Tables

A table is detected from aligned columns and kept whole, with its header row, so a number is read from its cell and not from a sentence.

**Input**

Page 1 of the thread's PDF, "2. Spend by vendor".

**Reproduce**

```bash
uv run python scripts/flow_probe.py blocks examples/flow/input/vendor-risk-review.pdf --kinds table
```

**Output**

One table block, as text and as rows:

<!-- output: s3-tables-out -->
```text
{"kind": "table", "page": 1, "box": [0.05, 0.26, 0.8, 0.35], "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nGlobex | US | 3.0 | Medium\nOrion | APAC | 1.2 | High", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Globex", "US", "3.0", "Medium"], ["Orion", "APAC", "1.2", "High"]], "parser": "pdf-table"}
```

> A table drawn only with ruled lines and no aligned text is not detected.

<!-- graph:begin -->
**In the graph**

Not applicable: The step runs before anything is written to Neo4j, on the content in memory, so there is no graph to draw.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/pdf/tables.py`
- Test: `tests/unit/test_docint_pdf.py`

<!-- stage-graph:begin -->
## In the graph

| Step | Picture | Nodes drawn | Relationships drawn |
|---|---|---|---|
| 1. Text and layout | not applicable, see the step | - | - |
| 2. Equations | not applicable, see the step | - | - |
| 3. Forms | not applicable, see the step | - | - |
| 4. Images | not applicable, see the step | - | - |
| 5. Charts | not applicable, see the step | - | - |
| 6. OCR | not applicable, see the step | - | - |
| 7. Tables | not applicable, see the step | - | - |
<!-- stage-graph:end -->

## Advantages

- Tables, charts and scanned pages are first-class blocks, not lost or flattened into text.
- Every block knows its page and its box, so an answer can point to the place on the page.
- Each extractor is separate, so a better one (Docling, ColPali) can replace one without touching the others.

## Limits

- OCR quality depends on the engine and the scan; low-confidence lines are flagged, not corrected.
- Vector charts, ruled-only tables, PDF equations and handwriting are not read.
- Chart values are read only when printed on the picture.

## Next steps

[Understanding](04-understanding.md) turns the blocks into one document model and chunks.
