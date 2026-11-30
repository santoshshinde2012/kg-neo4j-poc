# Business sources: Text

Step 5 of 7 in [Business sources](../01-business-sources.md), part 1 of 7 in the [document flow](../README.md). Previous: [Business sources: Excel](04-excel.md). Next: [Business sources: CSV, JSON, XML](06-csv-json-xml.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-business-sources-text-dark.svg">
    <img src="../../images/step-business-sources-text-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Business sources stage, step 5 of 7: Text." width="760">
  </picture>
</p>

A plain text file has no styling, so structure is inferred: a numbered or capitalized line is a heading, dashes are a list, and the rest are paragraphs.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `data/docint/types/notes.txt`: five lines of vendor notes

The whole file:

<!-- output: s1-text-in -->
```text
data/docint/types/notes.txt  (88 bytes, sha256 9d0bf5ae7e45)
  | 1. VENDOR NOTES
  | 
  | Orion is a single source for sensors.
  | 
  | - renew in March
  | - review spend
```

## Command

```bash
uv run python scripts/flow_probe.py describe data/docint/types/notes.txt
uv run python scripts/flow_probe.py blocks data/docint/types/notes.txt
```

## Output

The blocks the text reader made:

<!-- output: t1-text-out -->
```text
{"kind": "heading", "page": 1, "level": 1, "text": "1. VENDOR NOTES", "parser": "plain-text"}
{"kind": "paragraph", "page": 1, "text": "Orion is a single source for sensors.", "parser": "plain-text"}
{"kind": "list", "page": 1, "text": "- renew in March\n- review spend", "parser": "plain-text"}
```

## In the graph

Not applicable: The step reads one file and holds its result in memory; nothing is written to Neo4j.

## What to notice

- `1. VENDOR NOTES` is a level 1 heading because it is numbered and capitalized.
- The two dash lines are one `list` block, not two paragraphs.

## Limits

- Structure is guessed from the look of a line, so a plain note without numbering has no headings.

## Proof

- Code: `src/kg_poc/docint/readers/text.py`
- Test: `tests/unit/test_docint_text_readers.py`

Back to the stage guide: [Business sources](../01-business-sources.md). All steps: [the document flow](../README.md).
