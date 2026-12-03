# Business sources: CSV, JSON, XML

Step 6 of 7 in [Business sources](../01-business-sources.md), part 1 of 7 in the [document flow](../README.md). Previous: [Business sources: Text](05-text.md). Next: [Business sources: HTML, MD](07-html-md.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-business-sources-csv-json-xml-dark.svg">
    <img src="../../images/step-business-sources-csv-json-xml-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Business sources stage, step 6 of 7: CSV, JSON, XML." width="760">
  </picture>
</p>

CSV, JSON and XML are already data, so each becomes a table. CSV keeps its columns; JSON and XML are flattened to a path and a value so nothing nested is lost.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `data/docint/types/spend-export.csv`: four rows
- `data/docint/types/vendor-catalog.json`: two vendors with nested contacts
- `data/docint/types/vendor-feed.xml`: two vendor elements with an id attribute

The three files:

<!-- output: s1-data-in -->
```text
data/docint/types/spend-export.csv  (85 bytes, sha256 45dc1e73bdb8)
  | Vendor,Region,Spend,Risk
  | ABC Ltd,EU,4.5,Low
  | Globex,US,3.0,Medium
  | Orion,APAC,1.2,High
data/docint/types/vendor-catalog.json  (219 bytes, sha256 a94ff696479c)
  | {"vendors": [{"name": "ABC Ltd", "region": "EU", "risk": "Low", "contacts": [{"role": "Legal", "name": "Santosh Shinde"}]}, {"name": "Orion", "region": "APAC", "risk": "High", "contacts": []}], "updated": "2026-11-01"}
data/docint/types/vendor-feed.xml  (189 bytes, sha256 19fad3e6585e)
  | <?xml version="1.0" encoding="UTF-8"?>
  | <feed><vendor id="V1"><name>ABC Ltd</name><status>approved</status></vendor><vendor id="V2"><name>Orion</name><status>review</status></vendor></feed>
```

## Command

```bash
uv run python scripts/flow_probe.py describe data/docint/types/spend-export.csv data/docint/types/vendor-catalog.json data/docint/types/vendor-feed.xml
sources_data_out
uv run python scripts/flow_probe.py blocks data/docint/types/spend-export.csv
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-catalog.json
uv run python scripts/flow_probe.py blocks data/docint/types/vendor-feed.xml
```

## Output

The reader chosen for each, and one table block each:

<!-- output: s1-data-out -->
```text
data/docint/types/spend-export.csv
  true type: csv   reader: delimited-table   blocks: 1 (table 1)
data/docint/types/vendor-catalog.json
  true type: json   reader: json   blocks: 1 (table 1)
data/docint/types/vendor-feed.xml
  true type: xml   reader: xml   blocks: 1 (table 1)
```

The CSV as a table with its header row:

<!-- output: t1-csv-out -->
```text
{"kind": "table", "page": 1, "text": "Vendor | Region | Spend | Risk\nABC Ltd | EU | 4.5 | Low\nGlobex | US | 3.0 | Medium\nOrion | APAC | 1.2 | High", "rows": [["Vendor", "Region", "Spend", "Risk"], ["ABC Ltd", "EU", "4.5", "Low"], ["Globex", "US", "3.0", "Medium"], ["Orion", "APAC", "1.2", "High"]], "parser": "delimited-table"}
```

The JSON as `path | value` rows (the `text` field is cut for display; the rows are complete):

<!-- output: t1-json-out -->
```text
{"kind": "table", "page": 1, "text": "path | value\nvendors[0].name | ABC Ltd\nvendors[0].region | EU\nvendors[0].risk | Low\nvendors[0].contacts[0]....", "rows": [["path", "value"], ["vendors[0].name", "ABC Ltd"], ["vendors[0].region", "EU"], ["vendors[0].risk", "Low"], ["vendors[0].contacts[0].role", "Legal"], ["vendors[0].contacts[0].name", "Santosh Shinde"], ["vendors[1].name", "Orion"], ["vendors[1].region", "APAC"], ["vendors[1].risk", "High"], ["updated", "2026-11-01"]], "parser": "json"}
```

The XML in the same shape, with the attribute as `@id`:

<!-- output: t1-xml-out -->
```text
{"kind": "table", "page": 1, "text": "path | value\n/feed/vendor@id | V1\n/feed/vendor/name | ABC Ltd\n/feed/vendor/status | approved\n/feed/vendor@i...", "rows": [["path", "value"], ["/feed/vendor@id", "V1"], ["/feed/vendor/name", "ABC Ltd"], ["/feed/vendor/status", "approved"], ["/feed/vendor@id", "V2"], ["/feed/vendor/name", "Orion"], ["/feed/vendor/status", "review"]], "parser": "xml"}
```

## In the graph

Not applicable: The step reads one file and holds its result in memory; nothing is written to Neo4j.

## What to notice

- A CSV row stays a row; a JSON or XML tree becomes rows of `path | value`, so `vendors[0].name | ABC Ltd` can be found by a keyword.
- The same vendor appears in three files in three shapes; the graph stages merge them later.

## Limits

- Very large data files are read whole; there is no streaming reader in this POC.

## Proof

- Code: `src/kg_poc/docint/readers/csv_reader.py`, `src/kg_poc/docint/readers/structured.py`
- Test: `tests/unit/test_docint_text_readers.py`

Back to the stage guide: [Business sources](../01-business-sources.md). All steps: [the document flow](../README.md).
