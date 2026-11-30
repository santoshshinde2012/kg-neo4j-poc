# Intake: Detect type

Step 1 of 3 in [Intake](../02-intake.md), part 2 of 7 in the [document flow](../README.md). Previous: [Business sources: HTML, MD](../01-business-sources/07-html-md.md). Next: [Intake: Malware scan](02-malware-scan.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-intake-detect-type-dark.svg">
    <img src="../../images/step-intake-detect-type-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Intake stage, step 1 of 3: Detect type." width="760">
  </picture>
</p>

The extension on a file is a claim, not a fact. The front door reads the first bytes and the ZIP contents to find the true type, so the right reader gets the file and a mismatch is noted.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/vendor-risk-review.pdf`: the PDF of the sample, and a copy made on the spot named `renamed-scan.png`

Ten files, one per format, through the same check (no database, nothing stored):

<!-- output: t2-types-out -->
```text
{"file": "vendor-review.pptx", "extension": ".pptx", "true_type": "pptx", "notes": [], "stopped": null}
{"file": "vendor-risk-review.pdf", "extension": ".pdf", "true_type": "pdf", "notes": [], "stopped": null}
{"file": "supply-agreement.docx", "extension": ".docx", "true_type": "docx", "notes": [], "stopped": null}
{"file": "vendor-spend.xlsx", "extension": ".xlsx", "true_type": "xlsx", "notes": [], "stopped": null}
{"file": "notes.txt", "extension": ".txt", "true_type": "text", "notes": [], "stopped": null}
{"file": "spend-export.csv", "extension": ".csv", "true_type": "csv", "notes": [], "stopped": null}
{"file": "vendor-catalog.json", "extension": ".json", "true_type": "json", "notes": [], "stopped": null}
{"file": "vendor-feed.xml", "extension": ".xml", "true_type": "xml", "notes": [], "stopped": null}
{"file": "vendor-onboarding.html", "extension": ".html", "true_type": "html", "notes": [], "stopped": null}
{"file": "acme-supply-agreement-v2.md", "extension": ".md", "true_type": "markdown", "notes": [], "stopped": null}
```

## Command

```bash
uv run python scripts/flow_probe.py detect data/docint/types/vendor-review.pptx examples/flow/input/vendor-risk-review.pdf data/docint/types/supply-agreement.docx data/docint/types/vendor-spend.xlsx data/docint/types/notes.txt data/docint/types/spend-export.csv data/docint/types/vendor-catalog.json data/docint/types/vendor-feed.xml data/docint/types/vendor-onboarding.html examples/flow/input/acme-supply-agreement-v2.md
uv run python scripts/flow_probe.py intake-demo --only detect
```

## Output

Three files, the third being the PDF under a wrong name:

<!-- output: s2-detect-out -->
```text
malware scanner: none installed (local signature check only)
{"file": "vendor-risk-review.pdf", "true_type": "pdf", "sha256": "d7cff0c0ce44", "notes": [], "stopped": null}
{"file": "acme-supply-agreement-v2.md", "true_type": "markdown", "sha256": "ca24ee627ddc", "notes": [], "stopped": null}
{"file": "renamed-scan.png", "true_type": "pdf", "sha256": "d7cff0c0ce44", "notes": ["the extension says '.png' but the content is pdf"], "stopped": null}
```

## In the graph

Not applicable: The step checks the bytes of a file before it is read; nothing is written to Neo4j.

## What to notice

- Office files are all ZIPs; `pptx`, `docx` and `xlsx` are told apart by what is inside.
- `renamed-scan.png` is a PDF: the note says so, and the PDF reader will read it.
- The short `sha256` identifies the exact bytes and is what re-ingest compares later.

## Limits

- A file whose content matches no known type is `unknown` and is held, not guessed.

## Proof

- Code: `src/kg_poc/docint/frontdoor/types.py`
- Test: `tests/unit/test_docint_protect.py`

Back to the stage guide: [Intake](../02-intake.md). All steps: [the document flow](../README.md).
