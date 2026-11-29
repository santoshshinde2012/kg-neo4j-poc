# Walkthrough: one small use case, end to end

Someone asks, "How do I toast a bagel in the Toaster Oven 100?" The answer depends on the shelf you use, so a system
that blurts out one number will sometimes be wrong. This page follows that one question through the whole proof of
concept, one command at a time, with a tiny set of sample files you can read in a minute. Nothing here is typed in by
hand: every output below was saved from a real run on a Mac and is embedded as it was printed.

> [!NOTE]
> **Made-up data only.** The Toaster Oven 100 and its manual are invented. The larger demo (four appliances, seven
> questions) is explained in [the use case](use-case.md). This page uses a smaller set on purpose.

<details>
<summary><b>Steps</b></summary>

1. [The sample set](#1-the-sample-set)
2. [Set up](#2-set-up)
3. [Start Neo4j and check health](#3-start-neo4j-and-check-health)
4. [Dry run: what would be extracted](#4-dry-run-what-would-be-extracted)
5. [Build, check and publish the first release](#5-build-check-and-publish-the-first-release)
6. [Look at the graph](#6-look-at-the-graph)
7. [Ask questions](#7-ask-questions)
8. [A question that is refused, and one that is flagged](#8-a-question-that-is-refused-and-one-that-is-flagged)
9. [A new manual version: a bad release, then a good one](#9-a-new-manual-version-a-bad-release-then-a-good-one)
10. [Roll back](#10-roll-back)
11. [Clean up](#11-clean-up)
12. [All steps at a glance](#12-all-steps-at-a-glance)

</details>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough-flow-dark.svg">
    <img src="images/walkthrough-flow-light.svg" alt="The walkthrough in seven steps: sample files, a dry run, build with six gates, release R0001 goes live, ask a question, a new manual where R0002 fails and R0003 goes live, then roll back." width="900">
  </picture>
</p>

## 1. The sample set

One appliance, one manual with three short sections, and a second version of that manual for the release steps. The
files live in [`examples/walkthrough/`](../examples/walkthrough/). They use the same format as the larger demo data in
`data/datasets/`, so every command works the same way on them.

```text
examples/walkthrough/
  toaster-v1/   catalog.csv, vocabulary.json, golden.json, manuals/toaster-oven-100-manual-v1.md
  toaster-v2/   the same files, with the manual at version 2 (one temperature changes)
  queries/      the three Cypher queries used in step 6
  output/       the real output of every step on this page (written by scripts/capture_walkthrough.sh)
```

**The catalog** says which appliances exist and which manual belongs to each. This is the list the release checks
against, so a manual that goes missing is noticed.

```text
appliance_id,appliance_name,category,region,feature_ids,manual_id,manual_version,manual_file,supersedes_version
TO-100,Toaster Oven 100,Toaster oven,EU,FEAT-TIMER,MAN-100,1,manuals/toaster-oven-100-manual-v1.md,
```

**The vocabulary** is the controlled list of foods, modes and features. A name that is not on this list cannot enter
the graph. Three foods are listed, but only one of them will get a published setting.

```json
{
  "_note": "Made-up vocabulary for a proof of concept. No real brands, models or manuals.",
  "foods": [
    {
      "id": "FOOD-BAGEL",
      "name": "Bagel",
      "aliases": []
    },
    {
      "id": "FOOD-FROZEN-PIZZA",
      "name": "Frozen pizza",
      "aliases": []
    },
    {
      "id": "FOOD-WAFFLE",
      "name": "Waffle",
      "aliases": []
    }
  ],
  "modes": [
    {
      "id": "MODE-TOAST",
      "name": "Toast",
      "aliases": []
    },
    {
      "id": "MODE-BAKE",
      "name": "Bake",
      "aliases": []
    }
  ],
  "features": [
    {
      "id": "FEAT-TIMER",
      "name": "Toast timer",
      "aliases": []
    }
  ]
}
```

**The manual** has two pages. Page 1 has a cleaning passage. Page 2 has the cooking guide table, a footnote (`F1`)
and a note about a recipe that is still being tested.

```markdown
<!-- page 1 -->
# Toaster Oven 100 user manual

Appliance: Toaster Oven 100
Document: MAN-100, version 1, region EU
Made-up manual for a proof of concept. It is not a real appliance.

## Cleaning
Unplug the oven and let it cool. Empty the crumb tray after every use. Wipe the inside with a damp cloth.

<!-- page 2 -->
## Cooking guide
Use the settings in this table.

| Food | Mode | Temperature | Unit | Cook time | Accessory | Notes |
|---|---|---|---|---|---|---|
| Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 |
| Bagel | Toast | 190 | °C | 4 to 5 minutes | Crumb tray | |
| Frozen pizza | Bake | 425 | °F | 12 to 15 minutes | Wire rack | |

F1: Put the bagel halves in with the cut side up.

## Recipes in testing
Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet.
```

Three rows in that table are written on purpose to show three different outcomes:

| Row | Food, mode | What is special | What the POC does |
|---|---|---|---|
| 1 | Bagel, Toast, 200 °C | Wire rack, footnote F1 | Published as a fact |
| 2 | Bagel, Toast, 190 °C | Crumb tray instead of the wire rack | Published as a second fact, so a temperature needs the accessory |
| 3 | Frozen pizza, Bake, 425 **°F** | The contract accepts °C only | Held for review, never published |

The recipe "Waffle in Toast mode is still being tested" has no table row at all, so there is nothing to publish.

**The golden questions** are five reviewed questions with the status each must return. They are the last release gate:
a release that changes any of these answers does not go live.

```json
[
  {
    "question": "Which appliances can cook Bagel in Toast mode?",
    "status": "answered",
    "appliances": [
      "TO-100"
    ]
  },
  {
    "question": "Which appliances can cook Bagel in Toast mode, and at what temperature?",
    "status": "needs_context"
  },
  {
    "question": "Which appliances can cook Bagel in Toast mode, and at what temperature?",
    "context": {
      "region": "EU",
      "accessory": "Wire rack"
    },
    "status": "answered",
    "appliances": [
      "TO-100"
    ],
    "temperatures": {
      "TO-100": "200 °C"
    }
  },
  {
    "question": "Which appliances can cook Waffle in Toast mode?",
    "status": "no_extracted_assertion"
  },
  {
    "question": "What does the Toaster Oven 100 manual say about cleaning?",
    "status": "answered"
  }
]
```

**Version 2** of the manual changes one number. In `examples/walkthrough/toaster-v2/manuals/toaster-oven-100-manual-v2.md` the document line
reads `version 2`, and the first table row now reads:

```text
| Bagel | Toast | 180 | °C | 3 to 4 minutes | Wire rack | F1 |
```

## 2. Set up

You need Docker, [uv](https://docs.astral.sh/uv/) and the repository. No `.env` file is required, because the defaults
work. Copy the example file only if you want to change a port or the project name.

```bash
git clone https://github.com/santoshshinde2012/kg-neo4j-poc.git && cd kg-neo4j-poc
uv sync                      # create .venv and install dependencies, once
cp .env.example .env         # optional: only to change ports or the project name
```

> [!WARNING]
> The next command deletes the demo data in Docker so the release ids start at R0001. If you already loaded the larger
> demo and want to keep it, run `./run.sh backup` first.

## 3. Start Neo4j and check health

`reset` removes any earlier containers and data. `up` starts Neo4j, waits until Docker reports it healthy, and creates
the constraints and indexes.

```bash
./run.sh reset
```

```text

```

```bash
./run.sh up
```

```text
 Network kg-neo4j-poc_default Creating 
 Volume kg-neo4j-poc_neo4j-data Creating 
 Volume kg-neo4j-poc_neo4j-data Creating 
 Network kg-neo4j-poc_default Creating 
 Volume kg-neo4j-poc_neo4j-data Created 
 Volume kg-neo4j-poc_neo4j-data Created 
 Network kg-neo4j-poc_default Created 
 Network kg-neo4j-poc_default Created 
 Container kg-neo4j-poc-neo4j-1 Creating 
 Container kg-neo4j-poc-neo4j-1 Created 
 Container kg-neo4j-poc-neo4j-1 Starting 
 Container kg-neo4j-poc-neo4j-1 Started 
 Container kg-neo4j-poc-neo4j-1 Waiting 
 Container kg-neo4j-poc-neo4j-1 Healthy 
constraints and indexes are in place
Neo4j is up: bolt://localhost:17687  (browser: http://localhost:17474)
```

`health` checks four things. Right now there is no release, so it reports that and exits with status 1.

```bash
./run.sh health
```

```text
[OK]   server          Neo4j Kernel 2026.10.2 community
[OK]   database        neo4j online (read-write)
[OK]   schema          13/13 constraints, 18 indexes
[FAIL] active-release  none yet (run ./run.sh seed)
NOT ready
```

## 4. Dry run: what would be extracted

`ingest-report` reads the files and prints what would be published, held or reported as unsupported. It writes
nothing and needs no database.

```bash
./run.sh ingest-report examples/walkthrough/toaster-v1
```

```text
documents read: 1 ['MAN-100@1']
  reader markdown-text   MAN-100@1
unsupported (reported, not extracted): 0
held for review (not published to the graph): 1
  - MAN-100@1 p.2 (Cooking guide, row 3) [Frozen pizza / Bake / 425 °F]: unit '°F' is not in the contract ['°C']
warnings: 0
```

It read one document. Row 3 is held because its unit is `°F`, and the contract allows `°C` only. A held row is never
shown as a fact. It stays visible here so a person can fix it.

## 5. Build, check and publish the first release

`seed` does the whole job for one dataset: build a candidate release, run the six gates, and make it live only if
every blocking gate passes.

```bash
./run.sh seed examples/walkthrough/toaster-v1
```

```text
documents read: 1 ['MAN-100@1']
  reader markdown-text   MAN-100@1
unsupported (reported, not extracted): 0
held for review (not published to the graph): 1
  - MAN-100@1 p.2 (Cooking guide, row 3) [Frozen pizza / Bake / 425 °F]: unit '°F' is not in the contract ['°C']
warnings: 0
release R0001  dataset=toaster-v1  schema=manual-slice/1
  graph artifact   neo4j-graph:R0001
  passage artifact neo4j-fulltext:R0001
  documents        MAN-100@1 sha256:16fecce4a0ca
  counts           {'instructions': 2, 'passages': 7, 'held_for_review': 1, 'unsupported': 0}
  validation:
    [PASS] document-coverage     1 read, 0 unsupported and reported
    [PASS] review-queue          1 instruction(s) held, 0 file(s) unsupported, 0 warning(s)
    [PASS] graph-integrity       2 instructions, 7 entities, 1 documents, contract relationships only
    [PASS] evidence-alignment    2/2 assertions supported
    [PASS] retrieval-visibility  1/1 documents queryable
    [PASS] golden-questions      5/5 passed
  activated: readers now use R0001 (previous: none)
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/extraction-dark.svg">
    <img src="images/extraction-light.svg" alt="One manual becomes release content. The cooking guide table gives two use instructions for the graph, one held row, and passages. The cleaning and recipes sections become passages." width="672">
  </picture>
</p>

What happened, in order:

1. **Read.** The Markdown manual was split into pages and sections.
2. **Extract.** The table whose header matches the contract was parsed. Each row became a draft setting.
3. **Validate.** Rows 1 and 2 passed the contract. Row 3 was held.
4. **Write.** Two **use instructions** went into the graph, each tied to the appliance, food, mode and manual. Seven
   **passages** went into the text index: four sections of the manual and one passage per table row, including the held
   row, which is only ever used as a lead.
5. **Register.** The pair was recorded as release **R0001** with the SHA-256 of the manual.
6. **Gate.** Six checks ran against the candidate:

| Gate | Blocking | Result for R0001 | What it asked |
|---|---|---|---|
| `document-coverage` | yes | pass | Was the one catalog document read? |
| `review-queue` | no | pass | How many rows are held? (1, shown so nobody is surprised) |
| `graph-integrity` | yes | pass | Do counts match, and are only the allowed relationship types used? |
| `evidence-alignment` | yes | pass | Does each fact's passage say the same temperature, unit and accessory? (2 of 2) |
| `retrieval-visibility` | yes | pass | Can the document's passages be found in the index? |
| `golden-questions` | yes | pass | Do the five reviewed questions return the expected answers? (5 of 5) |

7. **Switch.** One transaction moved the active pointer to R0001. Readers use it from now on.

Health now passes, and `release active` shows the live release.

```bash
./run.sh health
```

```text
[OK]   server          Neo4j Kernel 2026.10.2 community
[OK]   database        neo4j online (read-write)
[OK]   schema          13/13 constraints, 18 indexes
[OK]   active-release  R0001 (toaster-v1), graph and passage artifacts complete
ready
```

```bash
./run.sh release active
```

```text
release  status     created_at                 dataset
R0001    active     2026-11-29T09:00:02+00:00  toaster-v1
```

The dataset column shows the folder name. Times are UTC.

## 6. Look at the graph

This is the graph that `seed` wrote for release R0001, drawn from the queries below by
`scripts/render_release_graph.py --sample`: ten nodes and ten relationships. The box holds the two use instructions.
Each one holds the temperature, accessory, cook time, region and footnote of one table row, so a temperature can never
be mixed with a food from another row. Everything in the box is for Bagel in Toast mode (the `FOR_FOOD` and `IN_MODE`
links), each instruction points to its appliance and to the manual that states it, and the appliance has its feature.
The appliance also links to its manual (`HAS_MANUAL`); that one link is not drawn, to keep the picture readable.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sample-graph-dark.svg">
    <img src="images/sample-graph-light.svg" alt="In release R0001, every use instruction in the box is for Bagel in Toast mode. Each instruction points to its appliance and to the manual that states it. Appliances point to their features. Below the graph, the vocabulary nodes no instruction points to: Frozen pizza, Waffle, Bake." width="864">
  </picture>
</p>

The three nodes at the bottom of the figure, the foods Frozen pizza and Waffle and the mode Bake, come from the
vocabulary and have no instruction, so no question about them can be answered from the graph. Step 8 shows exactly
that. The `Alias` lookup nodes and the release bookkeeping nodes are left out.

Every node carries a `release_id`, and all releases share one database, so each query names the release it wants.
The three queries are in `examples/walkthrough/queries/`. Run them through `cypher-shell` in the container.

**Nodes by label**

```cypher
MATCH (n {release_id: 'R0001'})
WHERE n:Appliance OR n:Feature OR n:Food OR n:Mode OR n:Manual OR n:UseInstruction
RETURN labels(n)[0] AS label, count(*) AS nodes
ORDER BY label;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/nodes-by-label.cypher
```

```text
label, nodes
"Appliance", 1
"Feature", 1
"Food", 3
"Manual", 1
"Mode", 2
"UseInstruction", 2
```

**The two published facts, joined back to their appliance, food and mode**

```cypher
MATCH (u:UseInstruction {release_id: 'R0001'})-[:FOR_APPLIANCE]->(a),
      (u)-[:FOR_FOOD]->(f),
      (u)-[:IN_MODE]->(m)
RETURN a.name AS appliance, f.name AS food, m.name AS mode,
       u.temperature_text + ' ' + u.unit AS temperature,
       u.accessory AS accessory, u.doc_version_id AS manual,
       u.page AS page, u.row AS row
ORDER BY row;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/use-instructions.cypher
```

```text
appliance, food, mode, temperature, accessory, manual, page, row
"Toaster Oven 100", "Bagel", "Toast", "200 °C", "Wire rack", "MAN-100@1", 2, 1
"Toaster Oven 100", "Bagel", "Toast", "190 °C", "Crumb tray", "MAN-100@1", 2, 2
```

**Relationships by type** (the `NAMES` lookup edges are excluded)

```cypher
MATCH (a {release_id: 'R0001'})-[r]->(b)
WHERE type(r) <> 'NAMES'
RETURN labels(a)[0] AS from_label, type(r) AS relationship,
       labels(b)[0] AS to_label, count(*) AS count
ORDER BY relationship, from_label;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/relationships.cypher
```

```text
from_label, relationship, to_label, count
"UseInstruction", "FOR_APPLIANCE", "Appliance", 2
"UseInstruction", "FOR_FOOD", "Food", 2
"Appliance", "HAS_FEATURE", "Feature", 1
"Appliance", "HAS_MANUAL", "Manual", 1
"UseInstruction", "IN_MODE", "Mode", 2
"UseInstruction", "STATED_IN", "Manual", 2
```

> [!TIP]
> To see the same graph in Neo4j Browser, open <http://localhost:17474> (user `neo4j`, password `kgpoc-local-only`)
> and paste `MATCH p = (u:UseInstruction {release_id: 'R0001'})-[]->() RETURN p`.

## 7. Ask questions

Each `ask` goes through the same four stages: the graph picks the facts, the passage store finds the exact manual
text, a support check compares the two, and only then is the answer printed with its citation.

**A "which" question.** The graph answers it. There are two facts, one per accessory, and no temperature is asked for.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode?"
```

```text
Q: Which appliances can cook Bagel in Toast mode?
Status: answered (release R0001)
Supported findings:
  - Toaster Oven 100 (region EU, Crumb tray)  <MAN-100@1 p.2 (Cooking guide, row 2)>
  - Toaster Oven 100 (region EU, Wire rack)  <MAN-100@1 p.2 (Cooking guide, row 1)>
Note: Manuals are region specific; this covers indexed regions ['EU'].
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

**The same question, asking for a temperature.** There are two possible temperatures, so the system does not pick one.
It lists the conditional entries and names what is missing.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?"
```

```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: needs_context (release R0001)
Conditional manual entries (no temperature is stated until the missing context is given):
  - Toaster Oven 100: 190 °C, Crumb tray, cook time '4 to 5 minutes', region EU  <MAN-100@1 p.2 (Cooking guide, row 2)>
  - Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>
Missing context:
  - region: manuals are written per region (power supply, accessories, safety rules), so a temperature needs the region
  - accessory: Toaster Oven 100 has separate entries for Crumb tray and Wire rack
Note: Showing conditional manual entries only. No temperature is stated for a specific setup.
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

**Add the missing context.** Now there is exactly one matching fact. Its passage is retrieved by the fact's evidence
identity (document, version, page, row) and checked. The answer includes the footnote and the citation
`<MAN-100@1 p.2 (Cooking guide, row 1)>`.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
```

```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

**The evidence check, shown.** `--json` prints the same answer with the fact, the passage that was quoted, and the
result of the support check. `"supported": true` with no failures is what allowed the answer to be printed.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack" --json
```

<details>
<summary>Full JSON output</summary>

```json
{
  "candidates": {},
  "citations": [
    {
      "evidence": {
        "doc_version_id": "MAN-100@1",
        "page": 2,
        "row": 1,
        "section": "Cooking guide",
        "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927"
      },
      "passage_id": "MAN-100@1:p2:t1:r1",
      "quote": "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 200; Unit: \u00b0C; Cook time: 3 to 4 minutes; Accessory: Wire rack; Notes: F1. Footnotes: F1: Put the bagel halves in with the cut side up."
    }
  ],
  "findings": [
    {
      "appliance_name": "Toaster Oven 100",
      "citation": {
        "evidence": {
          "doc_version_id": "MAN-100@1",
          "page": 2,
          "row": 1,
          "section": "Cooking guide",
          "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927"
        },
        "passage_id": "MAN-100@1:p2:t1:r1",
        "quote": "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 200; Unit: \u00b0C; Cook time: 3 to 4 minutes; Accessory: Wire rack; Notes: F1. Footnotes: F1: Put the bagel halves in with the cut side up."
      },
      "instruction": {
        "accessory": "Wire rack",
        "appliance_id": "TO-100",
        "assertion_id": "UI-ff78d72ed11a6d95",
        "cook_time": "3 to 4 minutes",
        "evidence": {
          "doc_version_id": "MAN-100@1",
          "page": 2,
          "row": 1,
          "section": "Cooking guide",
          "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927"
        },
        "extraction_run": "rules-v1",
        "food_id": "FOOD-BAGEL",
        "food_mention": "Bagel",
        "mode_id": "MODE-TOAST",
        "mode_mention": "Toast",
        "passage_id": "MAN-100@1:p2:t1:r1",
        "qualifiers": [
          {
            "marker": "F1",
            "text": "Put the bagel halves in with the cut side up."
          }
        ],
        "region": "EU",
        "temperature_text": "200",
        "temperature_value": 200.0,
        "unit": "\u00b0C"
      },
      "support": {
        "failures": [],
        "passage_id": "MAN-100@1:p2:t1:r1",
        "supported": true
      }
    }
  ],
  "missing_context": [],
  "notes": [],
  "question": "Which appliances can cook Bagel in Toast mode, and at what temperature?",
  "release_id": "R0001",
  "status": "answered",
  "temperature_requested": true,
  "unchecked_sources": [
    "Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked."
  ],
  "withheld": []
}
```

</details>

**A "what does it say" question.** The graph picks the manual (Toaster Oven 100, version 1) and the passage store
returns the cleaning passage from that manual only.

```bash
./run.sh ask "What does the Toaster Oven 100 manual say about cleaning?"
```

```text
Q: What does the Toaster Oven 100 manual say about cleaning?
Status: answered (release R0001)
Passages:
  - <MAN-100@1 p.1 (Cleaning)> Cleaning. Unplug the oven and let it cool. Empty the crumb tray after every use. Wipe the inside with a damp cloth.
Note: Passages are quoted from MAN-100@1 only (scoped by the graph).
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

## 8. A question that is refused, and one that is flagged

Both of these have text in the manual, but neither has a published fact. The system says so instead of guessing.

Every answer carries one of eight statuses. Both answers below are in the red group, `no_extracted_assertion`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/answer-statuses-dark.svg">
    <img src="images/answer-statuses-light.svg" alt="The eight answer statuses. Answered is the only one that states a finding. Needs context, ambiguous name and unknown name ask for more. No extracted assertion, withheld and evidence unavailable say there is nothing to prove an answer. Unsupported question is out of scope." width="900">
  </picture>
</p>

**No fact in the graph.** The manual says the waffle recipe is still being tested. The status is
`no_extracted_assertion`, the passage is shown only as a lead, and the note says that a missing fact is not proof that
the manual has no instruction.

```bash
./run.sh ask "Which appliances can cook Waffle in Toast mode?"
```

```text
Q: Which appliances can cook Waffle in Toast mode?
Status: no_extracted_assertion (release R0001)
Passages:
  - <MAN-100@1 p.2 (Recipes in testing)> Recipes in testing. Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet.
Note: No matching extracted assertion was found in this release. That is not evidence that the manual has no such instruction.
Note: Document search found 1 passage(s) naming both; they are leads for review, not a supported answer.
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

**A row that was held for review.** Row 3 (Frozen pizza at 425 °F) failed the contract in step 4, so it never reached
the graph. The question gets the same refusal, and the held row appears only as a lead. A reader can see the 425 °F
text, but the system does not state it as a supported setting.

```bash
./run.sh ask "Which appliances can cook Frozen pizza in Bake mode?"
```

```text
Q: Which appliances can cook Frozen pizza in Bake mode?
Status: no_extracted_assertion (release R0001)
Passages:
  - <MAN-100@1 p.2 (Cooking guide, row 3)> Cooking guide table (Cooking guide), manual MAN-100@1. Food: Frozen pizza; Mode: Bake; Temperature: 425; Unit: °F; Cook time: 12 to 15 minutes; Accessory: Wire rack; Notes: .
  - <MAN-100@1 p.2 (Cooking guide)> Cooking guide. Use the settings in this table. | Food | Mode | Temperature | Unit | Cook time | Accessory | Notes | |---|---|---|---|---|---|---| | Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 | | Bagel | T...
Note: No matching extracted assertion was found in this release. That is not evidence that the manual has no such instruction.
Note: Document search found 2 passage(s) naming both; they are leads for review, not a supported answer.
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

## 9. A new manual version: a bad release, then a good one

Manual version 2 changes the bagel setting on the wire rack from 200 °C to 180 °C. A new release is built beside the
live one, so the people asking keep getting R0001 answers while it is checked.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough-releases-dark.svg">
    <img src="images/walkthrough-releases-light.svg" alt="Release story in four steps. The first release passes all six gates and goes live. A bad build fails the evidence alignment and golden questions gates and is kept out. A fixed build passes and goes live with the new value. A rollback makes the first release live again." width="900">
  </picture>
</p>

First, a realistic mistake. `--fault` rebuilds the graph with the **old** 200 °C value, as if an index or a sync had
gone stale, while the manual passage says 180. This is the failure the evidence check exists to catch.

```bash
./run.sh release build examples/walkthrough/toaster-v2 --fault stale-temperature:TO-100:200
```

```text
release R0002  dataset=toaster-v2 (faults: stale-temperature:TO-100:200)  schema=manual-slice/1
  graph artifact   neo4j-graph:R0002
  passage artifact neo4j-fulltext:R0002
  documents        MAN-100@2 sha256:92badffdf9d2
  counts           {'instructions': 2, 'passages': 7, 'held_for_review': 1, 'unsupported': 0}
  validation:
    [PASS] document-coverage     1 read, 0 unsupported and reported
    [PASS] review-queue          1 instruction(s) held, 0 file(s) unsupported, 0 warning(s)
    [PASS] graph-integrity       2 instructions, 7 entities, 1 documents, contract relationships only
    [FAIL] evidence-alignment    1/2 assertions supported; first failures: MAN-100@2 p.2 (Cooking guide, row 1): passage does not state the temperature '200'
    [PASS] retrieval-visibility  1/1 documents queryable
    [FAIL] golden-questions      4/5 passed; 'Which appliances can cook Bagel in Toast mode, and at what temperature?': expected answered, got withheld
  NOT activated: R0002 failed validation; readers still use the current release
```

The command exits with status 1. `evidence-alignment` found a fact whose passage does not state its temperature, and
`golden-questions` found that a reviewed question now comes back `withheld`. Both gates block, so R0002 does not go
live and readers stay on R0001.

```bash
./run.sh release list
```

```text
release  status     created_at                 dataset
R0001    active     2026-11-29T09:00:02+00:00  toaster-v1
R0002    failed     2026-11-29T09:00:24+00:00  toaster-v2 (faults: stale-temperature:TO-100:200)
```

Now build the same manual correctly and switch to it if it passes. The `--switch` flag is what makes it go live.

```bash
./run.sh release build examples/walkthrough/toaster-v2 --switch
```

```text
release R0003  dataset=toaster-v2  schema=manual-slice/1
  graph artifact   neo4j-graph:R0003
  passage artifact neo4j-fulltext:R0003
  documents        MAN-100@2 sha256:92badffdf9d2
  counts           {'instructions': 2, 'passages': 7, 'held_for_review': 1, 'unsupported': 0}
  validation:
    [PASS] document-coverage     1 read, 0 unsupported and reported
    [PASS] review-queue          1 instruction(s) held, 0 file(s) unsupported, 0 warning(s)
    [PASS] graph-integrity       2 instructions, 7 entities, 1 documents, contract relationships only
    [PASS] evidence-alignment    2/2 assertions supported
    [PASS] retrieval-visibility  1/1 documents queryable
    [PASS] golden-questions      5/5 passed
  activated: readers now use R0003 (previous: R0001)
```

All six gates pass, and the pointer moved from R0001 to R0003 in one transaction. The same question now returns the
new value, with a citation to version 2 of the manual:

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
```

```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0003)
Supported findings:
  - Toaster Oven 100: 180 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@2 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

## 10. Roll back

Suppose version 2 turns out to be wrong after it went live. One command moves the pointer back to the previous
release. R0001 is still complete, so nothing has to be rebuilt.

```bash
./run.sh release rollback
```

```text
rolled back: active release R0001 (was R0003)
```

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
```

```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

The answer is back to 200 °C, cited to `MAN-100@1`. The list and the history show everything that happened. The
history is append-only, so it is also the audit trail.

```bash
./run.sh release list
```

```text
release  status     created_at                 dataset
R0001    active     2026-11-29T09:00:02+00:00  toaster-v1
R0002    failed     2026-11-29T09:00:24+00:00  toaster-v2 (faults: stale-temperature:TO-100:200)
R0003    retired    2026-11-29T09:00:26+00:00  toaster-v2
```

```bash
./run.sh release history
```

```text
2026-11-29T09:00:02+00:00  registered        R0001  toaster-v1
2026-11-29T09:00:07+00:00  status:validated  R0001  document-coverage=ok; review-queue=ok; graph-integrity=ok; evidence-alignment=ok; retrieval-visibility=ok; golden-questions=ok
2026-11-29T09:00:07+00:00  activated         R0001  previous=None
2026-11-29T09:00:24+00:00  registered        R0002  toaster-v2 (faults: stale-temperature:TO-100:200)
2026-11-29T09:00:25+00:00  status:failed     R0002  document-coverage=ok; review-queue=ok; graph-integrity=ok; evidence-alignment=FAIL; retrieval-visibility=ok; golden-questions=FAIL
2026-11-29T09:00:26+00:00  registered        R0003  toaster-v2
2026-11-29T09:00:27+00:00  status:validated  R0003  document-coverage=ok; review-queue=ok; graph-integrity=ok; evidence-alignment=ok; retrieval-visibility=ok; golden-questions=ok
2026-11-29T09:00:27+00:00  activated         R0003  previous=R0001
2026-11-29T09:00:28+00:00  activated         R0001  previous=R0003
```

The failed release R0002 has no use any more. `discard` removes its graph and passage artifacts and keeps its record.

```bash
./run.sh release discard R0002
```

```text
discarded artifacts of R0002
```

```bash
./run.sh status
```

```text
NAME                   IMAGE                                                                                                      COMMAND                  SERVICE   CREATED          STATUS                    PORTS
kg-neo4j-poc-neo4j-1   neo4j:2026.10.2-community-trixie@sha256:eedb3acecd599df040cc3eef195f7b2bc723876b12dbef87de470989a3104bf0   "tini -g -- /startup…"   neo4j     52 seconds ago   Up 51 seconds (healthy)   127.0.0.1:17474->7474/tcp, 127.0.0.1:17687->7687/tcp
release  status     created_at                 dataset
R0001    active     2026-11-29T09:00:02+00:00  toaster-v1
R0002    discarded  2026-11-29T09:00:24+00:00  toaster-v2 (faults: stale-temperature:TO-100:200)
R0003    retired    2026-11-29T09:00:26+00:00  toaster-v2
```

## 11. Clean up

`down` stops the containers and keeps the data. `reset` also deletes the data volume.

```bash
./run.sh down
```

```text
 Container kg-neo4j-poc-neo4j-1 Stopping 
 Container kg-neo4j-poc-neo4j-1 Stopped 
 Container kg-neo4j-poc-neo4j-1 Removing 
 Container kg-neo4j-poc-neo4j-1 Removed 
 Network kg-neo4j-poc_default Removing 
 Network kg-neo4j-poc_default Removed 
```

```bash
./run.sh reset
```

```text
 Volume kg-neo4j-poc_neo4j-data Removing 
 Volume kg-neo4j-poc_neo4j-data Removed 
```

To get back to the larger demo, run `./run.sh up` and `./run.sh demo`.

## 12. All steps at a glance

| # | Command | What it shows |
|---|---|---|
| 1 | `./run.sh reset`, `./run.sh up` | a clean Neo4j with constraints and indexes |
| 2 | `./run.sh health` | not ready until a release is live |
| 3 | `./run.sh ingest-report examples/walkthrough/toaster-v1` | extraction and the held row, no database needed |
| 4 | `./run.sh seed examples/walkthrough/toaster-v1` | build, six gates, release R0001 goes live |
| 5 | Cypher queries | the graph the build wrote: 10 nodes, 10 relationships |
| 6 | `./run.sh ask ...` (three forms) | graph lookup, passage retrieval, evidence check, cited answer |
| 7 | `./run.sh ask ... --json` | the support check itself |
| 8 | `./run.sh ask ...` for Waffle and Frozen pizza | refused or flagged instead of guessed |
| 9 | `./run.sh release build ... --fault ...` | a bad candidate is stopped by two gates |
| 10 | `./run.sh release build ... --switch` | a good candidate goes live, answers change |
| 11 | `./run.sh release rollback` | answers return to the previous release |
| 12 | `./run.sh release list`, `history`, `discard`, `status` | the record of what happened |
| 13 | `./run.sh down`, `./run.sh reset` | stop, then delete everything |

To regenerate every output on this page from a clean database, run `scripts/capture_walkthrough.sh`. It deletes the demo
data first. A test keeps this page identical to the saved files in `examples/walkthrough/output/`.

## Where to go next

- The larger demo and the reasons for each design choice: [the use case](use-case.md) and [design notes](design-notes.md)
- Commands, settings and troubleshooting: the [README](../README.md#quick-start)
- Running it day to day: [operations.md](operations.md)
