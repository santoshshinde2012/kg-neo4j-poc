# Walkthrough: one small use case, end to end

Someone asks, "How do I toast a bagel in the Toaster Oven 100?" The answer depends on the shelf you use, so a system
that blurts out one number will sometimes be wrong. This page follows that one question through the whole proof of
concept, one command at a time, with a tiny set of sample files you can read in a minute. Nothing here is typed in by
hand or mocked up: every output was saved from a real run on a Mac, and every picture of the graph is a screenshot of
the live Neo4j Browser.

By the end you will know:

- **the use case**: why one question can have several correct answers, and why a wrong answer is worse than no answer;
- **how the system works**: how a manual becomes a checked release, and how one question is answered step by step;
- **what Neo4j does**: what a property graph is, what is stored where, and the real Cypher the code runs;
- **where an answer comes from**: the exact lines of the source document behind each answer;
- **what it gives you and what it does not**: the advantages, each tied to a step, and the honest limits.

> [!NOTE]
> **Made-up data only.** The Toaster Oven 100 and its manual are invented. The larger demo (four appliances, seven
> questions) is explained in [the use case](use-case.md). This page uses a smaller set on purpose.

## The whole system on one page

This page follows the first slice of the system: appliance manuals, a checked release and a rollback. The system has a
second layer for business documents (contracts, vendor reviews, PDFs with tables, charts and scanned pages). Both layers
share one Neo4j database and one `./run.sh verify`. The picture shows the seven stages every file passes through in the
document layer. Each stage has its own guide with the real input and output of every box.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/stage-map-dark.svg">
    <img src="images/stage-map-light.svg" alt="The seven stages from files to answers: business sources, intake, content extraction, understanding, graph building, knowledge stores, and use and operate, with every box in each stage." width="900">
  </picture>
</p>

| Stage | Guide | What happens |
|---|---|---|
| 1 Business sources | [flow guide 1](flow/01-business-sources.md) | PDF, Office, text, data, web and archive files are the input |
| 2 Intake | [flow guide 2](flow/02-intake.md) | detect the true type, scan for malware, capture the source's access rules |
| 3 Content extraction | [flow guide 3](flow/03-content-extraction.md) | text, layout, tables, forms, equations, images, charts and OCR become typed blocks |
| 4 Understanding | [flow guide 4](flow/04-understanding.md) | a vision model, one document model, chunking and personal-data masking |
| 5 Graph building | [flow guide 5](flow/05-graph-building.md) | ontology, entities and relations, entity resolution, communities |
| 6 Knowledge stores | [flow guide 6](flow/06-knowledge-stores.md) | graph, vector index, keyword index, provenance and versions in one Neo4j |
| 7 Use and operate | [flow guide 7](flow/07-use-and-operate.md) | hybrid retrieval, cited answers, feedback, monitoring and re-ingest |

An answer always ends on one rung of the answer ladder: ANSWER, ANSWER WITH A WARNING, PARTIAL ANSWER or COULD NOT
ANSWER. [The documents walkthrough](document-walkthrough.md) runs the mixed PDF and the contract through all seven
stages, shows all four rungs with real output, and finishes with the advantages, limits and next steps. It also covers
re-ingest: after a file changes, `./run.sh docs reingest FOLDER` reads only what is new or changed and rebuilds the
graph, the indexes and the community reports on top. The [CLI reference](cli.md) lists every command, and
[the rollout notes](rollout.md) and [infrastructure notes](infrastructure.md) cover what comes after the proof of
concept. The [documentation index](README.md) lists every page, and the [configuration reference](configuration.md),
[troubleshooting page](troubleshooting.md), [glossary](glossary.md) and [code structure](architecture.md) answer the
usual follow-up questions.

## How to read this page

- **Read it top to bottom once.** Each step builds on the one before. After that, use the contents list to jump around.
- **Text outputs are real.** Each gray block under a command is the saved output of that command. A test fails if this
  page and the saved files in `examples/walkthrough/output/` differ.
- **There are three kinds of pictures.**
  1. *Diagrams* are drawn by code from the same data and come in a light and a dark version. Your viewer picks one.
  2. *Neo4j Browser screenshots* are taken from the running database with a headless browser, once in the Browser's light
     theme and once in its dark theme, so they come in a light and a dark version too. Each has its Cypher query file
     and a count of what it draws under it.
  3. *Terminal snapshots* are the saved output of a command drawn as a dark terminal window. They are also a single
     version.
- **Everything can be rebuilt.** `scripts/capture_walkthrough.sh` starts from an empty database and regenerates every
  output, screenshot and snapshot on this page. It takes about five minutes.
- **Short on time?** Look at the pictures in steps 5, 6, 7 and 9, then read [what this shows](#13-what-this-shows).

<details>
<summary><b>Contents</b></summary>

- [The whole system on one page](#the-whole-system-on-one-page)
- [The document we follow](#the-document-we-follow)
- [The idea in two minutes](#the-idea-in-two-minutes)
- [The parts of the system](#the-parts-of-the-system)
- [Neo4j in five minutes](#neo4j-in-five-minutes)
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
13. [What this shows: advantages, limits and when to use it](#13-what-this-shows)

</details>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough-flow-dark.svg">
    <img src="images/walkthrough-flow-light.svg" alt="The walkthrough in seven steps: sample files, a dry run, build with six gates, release R0001 goes live, ask a question, a new manual where R0002 fails and R0003 goes live, then roll back." width="900">
  </picture>
</p>

## The document we follow

Everything on this page starts from one made-up manual: two pages and 24 lines. This is how a reader sees it. The
question later on is answered from the table on page 2.

<p align="center">
  <img src="images/walkthrough/doc-manual.svg" alt="The sample manual drawn as two document pages: a title block, a cleaning section, a cooking guide table with a footnote, and a note about a recipe still being tested." width="640">
</p>

This is the same file as text, with line numbers. Line numbers are how the rest of the page points at evidence: "line
17" always means line 17 of `examples/walkthrough/toaster-v1/manuals/toaster-oven-100-manual-v1.md`.

<!-- generated: manual-numbered -->
```text
 1  <!-- page 1 -->
 2  # Toaster Oven 100 user manual
 3
 4  Appliance: Toaster Oven 100
 5  Document: MAN-100, version 1, region EU
 6  Made-up manual for a proof of concept. It is not a real appliance.
 7
 8  ## Cleaning
 9  Unplug the oven and let it cool. Empty the crumb tray after every use. Wipe the inside with a damp cloth.
10
11  <!-- page 2 -->
12  ## Cooking guide
13  Use the settings in this table.
14
15  | Food | Mode | Temperature | Unit | Cook time | Accessory | Notes |
16  |---|---|---|---|---|---|---|
17  | Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 |
18  | Bagel | Toast | 190 | °C | 4 to 5 minutes | Crumb tray | |
19  | Frozen pizza | Bake | 425 | °F | 12 to 15 minutes | Wire rack | |
20
21  F1: Put the bagel halves in with the cut side up.
22
23  ## Recipes in testing
24  Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet.
```
<!-- /generated -->

Four files make up the input. The manual above is one of them. The other three are shown in full in
[step 1](#1-the-sample-set): the **catalog** (which appliance has which manual), the **vocabulary** (the foods, modes and
features a name may be) and the **golden questions** (five reviewed questions with their expected statuses).

**What version 2 changes.** The second manual is the same file with two lines different. This is the real difference
between the two files, and it is the only thing the release steps in [step 9](#9-a-new-manual-version-a-bad-release-then-a-good-one)
have to handle:

<!-- generated: v2-diff -->
```diff
--- examples/walkthrough/toaster-v1/manuals/toaster-oven-100-manual-v1.md
+++ examples/walkthrough/toaster-v2/manuals/toaster-oven-100-manual-v2.md
@@ -4,3 +4,3 @@
 Appliance: Toaster Oven 100
-Document: MAN-100, version 1, region EU
+Document: MAN-100, version 2, region EU
 Made-up manual for a proof of concept. It is not a real appliance.
@@ -16,3 +16,3 @@
 |---|---|---|---|---|---|---|
-| Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 |
+| Bagel | Toast | 180 | °C | 3 to 4 minutes | Wire rack | F1 |
 | Bagel | Toast | 190 | °C | 4 to 5 minutes | Crumb tray | |
```
<!-- /generated -->

To follow this one document from the file to a cited answer and back, see
[7.4 Follow one document end to end](#74-follow-one-document-end-to-end).

## The idea in two minutes

**The problem.** A manual says a bagel toasts at 200 °C on the wire rack and at 190 °C on the crumb tray. A person
asks "what temperature?" and expects one number. A plain text search finds the right page, but it cannot tell which
number belongs to which shelf. A language model might pick one with confidence and be wrong. For a cooking time that is
a burnt bagel. For a safety limit it is worse.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/question-context-dark.svg">
    <img src="images/question-context-light.svg" alt="One question can have several answers, because the model, region, accessory, mode, footnote and manual version each change it. The result is one cited answer." width="760">
  </picture>
</p>

**The idea.** Keep the *facts* in a graph, where "this appliance, this food, this mode, this shelf, this number" are
connected and checked. Keep the *words* in a text index, so every fact can be shown with the sentence it came from. Then
answer only when the two agree.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/graph-plus-documents-dark.svg">
    <img src="images/graph-plus-documents-light.svg" alt="Which things are connected is answered by the graph. What does it say is answered by manual passages. A support check compares both before one cited answer is given." width="760">
  </picture>
</p>

Five ideas carry the whole design. You will meet each one in a step below.

| Idea | In plain words | Where you see it |
|---|---|---|
| Facts and text live apart | The graph holds connected facts. The text index holds the exact words. | [Step 6](#6-look-at-the-graph) |
| Check before you answer | Each fact must be backed by a passage that states the same value. | [Step 7](#7-ask-questions) |
| Refuse with a reason | Eight answer statuses. Only one of them states a finding. | [Step 8](#8-a-question-that-is-refused-and-one-that-is-flagged) |
| Ship in releases | Build beside the live version, run six gates, then switch one pointer. | [Steps 5 and 9](#9-a-new-manual-version-a-bad-release-then-a-good-one) |
| Every fact has an address | Manual, version, page, table and row, so a reader can check it. | [Step 7](#7-ask-questions) |

## The parts of the system

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/architecture-dark.svg">
    <img src="images/architecture-light.svg" alt="run.sh and the CLI call the core: ingest, release manager, six gates and the ask service. The core depends only on ports. Adapters implement the ports: Neo4j graph, passages and registry in Docker, files on disk, and in-memory stores." width="900">
  </picture>
</p>

| Part | Job | Where it is in this page |
|---|---|---|
| `./run.sh` and the CLI | One entry point for every command. | every step |
| Ingest | Reads files, extracts rows by a fixed contract, holds rows that fail it. | [Steps 4 and 5](#4-dry-run-what-would-be-extracted) |
| Release manager | Builds a candidate, runs six gates, switches the pointer, rolls back. | [Steps 5, 9 and 10](#5-build-check-and-publish-the-first-release) |
| Answering service | Pins one release, finds facts, finds passages, checks support, answers or refuses. | [Steps 7 and 8](#7-ask-questions) |
| Neo4j | Holds the graph, the passages (full-text index) and the release registry. | [Step 6](#6-look-at-the-graph) |

The next picture shows what Neo4j is used for here. It does three jobs in one database, and each job is a different set
of nodes: the **graph** of facts, the **passages** with a full-text index, and the **release registry** that says which
version readers see.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/neo4j-roles-dark.svg">
    <img src="images/neo4j-roles-light.svg" alt="What Neo4j does here. The application talks to one Neo4j Community database over Bolt. Neo4j stores nodes and relationships, enforces uniqueness constraints, keeps range indexes, runs full-text search over passages, holds the release registry, and switches the active release in one transaction. The document layer adds a vector index. Graph Data Science, clustering and role-based access are not used." width="900">
  </picture>
</p>

## Neo4j in five minutes

Neo4j is a **property graph** database. If you have used tables, the shortest way to see it is this:

- A **node** is a thing. It has one or more **labels** (its type, like `Appliance`) and any number of **properties**
  (name and value pairs, like `name: "Toaster Oven 100"`).
- A **relationship** connects two nodes. It has a **type** (like `FOR_FOOD`) and a direction. It can have properties too.
- **Cypher** is the query language. You draw the pattern you want with parentheses for nodes and arrows for
  relationships, and Neo4j finds every place in the data that matches it.

The picture below uses the real data of this walkthrough.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/property-graph-dark.svg">
    <img src="images/property-graph-light.svg" alt="A property graph in four words, shown with the sample. A use instruction node has the label UseInstruction and properties such as accessory Wire rack, temperature 200 and unit degrees C. Relationships connect it to the food Bagel, the mode Toast, the appliance Toaster Oven 100 and the manual MAN-100 version 1. A node is a thing, a label is its kind, a relationship is a typed link and a property is a named value." width="900">
  </picture>
</p>

Why this fits the problem: one question touches four things at once (an appliance, a food, a mode and a manual). In a
relational database that is a join across four tables, written every time. In Neo4j the connections are stored as
relationships, so the same question is one pattern that follows them. You will see the real query in
[step 7](#7-ask-questions).

Three Neo4j features carry the rest of the page:

| Feature | What it does here | Where you see it |
|---|---|---|
| Labels and properties | Every node carries a `release_id`, so releases never mix. | [Step 6](#6-look-at-the-graph), [step 9](#9-a-new-manual-version-a-bad-release-then-a-good-one) |
| Constraints and indexes | Keep keys unique and lookups fast. | [Step 6](#6-look-at-the-graph) |
| Full-text index and `SEARCH` | Finds the passage that holds the words, with a relevance score. | [Steps 6 and 7](#6-look-at-the-graph) |

## 1. The sample set

**In:** Nothing yet. The files are in the repository, and no command runs in this step. **Out:** An understanding of the sample: one appliance, a manual with three short sections, a second manual version and the golden questions.

Previous: [Neo4j in five minutes](#neo4j-in-five-minutes). Next: [2. Set up](#2-set-up).

One appliance, one manual with three short sections, and a second version of that manual for the release steps. The
files live in [`examples/walkthrough/`](../examples/walkthrough/). They use the same format as the larger demo data in
`data/datasets/`, so every command works the same way on them.

```text
examples/walkthrough/
  toaster-v1/   catalog.csv, vocabulary.json, golden.json, manuals/toaster-oven-100-manual-v1.md
  toaster-v2/   the same files, with the manual at version 2 (one temperature changes)
  queries/      the nine Cypher queries used in steps 6, 7 and 9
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
and a note about a recipe that is still being tested. A rendered view of it, and a copy with line numbers, are
[at the top of this page](#the-document-we-follow).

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

**In the graph.** Not applicable: nothing is in Neo4j yet.

**Limits.** The sample is tiny on purpose: one appliance, three sections and two versions. It shows the mechanism, not the scale (see [13.2](#132-limits-stated-plainly)).

## 2. Set up

**In:** A machine with Docker and uv, and a clone of the repository. **Out:** A Python environment with every dependency installed. Neo4j is not started yet.

Previous: [1. The sample set](#1-the-sample-set). Next: [3. Start Neo4j and check health](#3-start-neo4j-and-check-health).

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

**In the graph.** Not applicable: nothing is written to Neo4j yet.

**Limits.** Docker and uv must already be installed; this step does not install them. The defaults work without a `.env` file, and the ports and project name can be changed there.

## 3. Start Neo4j and check health

**In:** The installed project and Docker. **Out:** A healthy, empty Neo4j with its constraints and indexes, and a health report that says "NOT ready" until a release is live.

Previous: [2. Set up](#2-set-up). Next: [4. Dry run: what would be extracted](#4-dry-run-what-would-be-extracted).

`reset` removes any earlier containers and data. `up` starts Neo4j in Docker, waits until it reports healthy, and
creates the constraints and indexes. The database is empty after this step.

```bash
./run.sh reset
```

<!-- output: 01-reset -->
```text
 Container kg-neo4j-poc-neo4j-1 Stopping 
 Container kg-neo4j-poc-neo4j-1 Stopped 
 Container kg-neo4j-poc-neo4j-1 Removing 
 Container kg-neo4j-poc-neo4j-1 Removed 
 Volume kg-neo4j-poc_neo4j-data Removing 
 Network kg-neo4j-poc_default Removing 
 Volume kg-neo4j-poc_neo4j-data Removed 
 Network kg-neo4j-poc_default Removed 
```

```bash
./run.sh up
```

<!-- output: 02-up -->
```text
 Volume kg-neo4j-poc_neo4j-data Creating 
 Network kg-neo4j-poc_default Creating 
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

Neo4j is now running. You can open its Browser at <http://localhost:17474> and sign in with user `neo4j` and password
`kgpoc-local-only` (a development password that only works on your own machine). You will use it in
[step 6](#6-look-at-the-graph).

`health` checks four things: the server, the database, the schema and the active release. Right now there is no release,
so it reports that and exits with status 1.

```bash
./run.sh health
```

<!-- output: 03-health-before -->
```text
[OK]   server          Neo4j Kernel 2026.10.2 community
[OK]   database        neo4j online (read-write)
[OK]   schema          13/13 constraints, 18 indexes
[FAIL] active-release  none yet (run ./run.sh seed)
NOT ready
```

**In the graph.** Not applicable: the database is empty, so there is nothing to draw until step 5.

**Limits.** `reset` deletes the data of this project in Docker (run `./run.sh backup` first to keep it). This is one local Neo4j Community instance, not a cluster.

## 4. Dry run: what would be extracted

**In:** The files of `examples/walkthrough/toaster-v1`. **Out:** A report of the rows that would become facts and the rows that would be held. Nothing is written.

Previous: [3. Start Neo4j and check health](#3-start-neo4j-and-check-health). Next: [5. Build, check and publish the first release](#5-build-check-and-publish-the-first-release).

`ingest-report` reads the files and prints what would be published, held or reported as unsupported. It writes
nothing and needs no database. This is the first half of the pipeline below, run on its own.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/ingest-flow-dark.svg">
    <img src="images/ingest-flow-light.svg" alt="How a manual becomes a release. The catalog and vocabulary feed the name matching step. The manual file is read page by page, its tables are parsed and merged across pages, names are matched, and each row is checked. Accepted rows become use instructions. Rows that fail a check are held for review and never reach the graph. The manual text becomes passages. Use instructions and passages are stored together under one release id." width="900">
  </picture>
</p>

```bash
./run.sh ingest-report examples/walkthrough/toaster-v1
```

<!-- output: 04-ingest-report -->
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

**In the graph.** Not applicable: a dry run writes nothing to Neo4j.

**Limits.** The dry run applies only the extraction rules and the contract. It does not run the gates and does not look at what Neo4j holds.

## 5. Build, check and publish the first release

**In:** The `toaster-v1` folder. **Out:** Release R0001, live, with the result of each of the six gates.

Previous: [4. Dry run: what would be extracted](#4-dry-run-what-would-be-extracted). Next: [6. Look at the graph](#6-look-at-the-graph).

`seed` does the whole job for one dataset: build a candidate release, run the six gates, and make it live only if
every blocking gate passes. The picture above is the whole path. The last two boxes, the gates and the release tag, are
new in this step.

```bash
./run.sh seed examples/walkthrough/toaster-v1
```

<p align="center">
  <img src="images/walkthrough/term-seed.svg" alt="Terminal snapshot of the seed command. The manual is read, one row is held, release R0001 is built, all six gates pass and readers now use R0001." width="900">
</p>

<details>
<summary>The same output as text</summary>

<!-- output: 05-seed -->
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

</details>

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

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/gates-dark.svg">
    <img src="images/gates-light.svg" alt="Six release gates run in order: document coverage, review queue (reports only), graph integrity, evidence alignment, retrieval visibility and golden questions. If every blocking gate passes the release goes live, otherwise it is kept out." width="900">
  </picture>
</p>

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

<!-- output: 06-health-after -->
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

<!-- output: 07-release-active -->
```text
release  status     created_at                 dataset
R0001    active     2026-12-01T04:37:34+00:00  toaster-v1
```

The dataset column shows the folder name. Times are UTC.

**In the graph.** Drawn in [6.2](#62-the-graph-in-neo4j-browser): the graph of release R0001, with its counts.

**Limits.** The gates check this sample's contract and the golden questions, nothing more. The review queue gate only reports and never blocks. A release goes live only if every blocking gate passes.

## 6. Look at the graph

**In:** Release R0001 in Neo4j. **Out:** Pictures, counts and Cypher queries that show what the release holds.

Previous: [5. Build, check and publish the first release](#5-build-check-and-publish-the-first-release). Next: [7. Ask questions](#7-ask-questions).

This step opens the database in four ways: a drawing of the graph, real screenshots from Neo4j Browser, Cypher queries
with their results, and the schema (indexes and constraints). Every node carries a `release_id`, and all releases share
one database, so each query names the release it wants.

### 6.1 The graph as a picture

This is the graph that `seed` wrote for release R0001, drawn from the queries in 6.3 by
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

### 6.2 The graph in Neo4j Browser

The pictures below are real screenshots of Neo4j Browser connected to the database you just filled. To get the same view,
open <http://localhost:17474>, sign in (user `neo4j`, password `kgpoc-local-only`), paste the query named under each
picture and press Ctrl+Enter (Cmd+Enter on a Mac). The colors are one style sheet, written by `scripts/browser_style.py` and committed as `examples/neo4j-browser/release.grass` (import it with `:style`, as
[the views guide](graph-views.md#open-a-view-yourself) shows), so every picture reads the same way, in the light and in
the dark theme: **blue** is the appliance, **green** a use instruction, **orange** a food, **purple** a mode, **pink** a feature, **gray** a manual, **yellow** a passage.

**The whole sample graph.** Seven nodes joined by the ten relationships from 6.1. The query asks for paths, which is why
the relationship lines are drawn. Each green node is one table row, with its shelf and temperature as the caption. The
three vocabulary nodes that no instruction points to (Frozen pizza, Waffle and Bake) have no relationship, so a query for
paths does not return them. That is why this shot has seven nodes while 6.1 and 6.3 count ten.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-full-graph-dark.png">
    <img src="images/walkthrough/browser-full-graph-light.png" alt="Neo4j Browser showing the sample graph for release R0001 with its seven connected nodes. Two green use instruction nodes, Wire rack 200 and Crumb tray 190, connect to the blue Toaster Oven 100 appliance, the orange Bagel food, the purple Toast mode and the gray manual node, and the appliance links to a pink timer feature and the manual, with a relationship line for each link." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-full-graph.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-full-graph -->
```text
Nodes drawn: 7
  UseInstruction    2
  Appliance         1
  Feature           1
  Food              1
  Manual            1
  Mode              1
Relationships drawn: 10
  FOR_APPLIANCE     2
  FOR_FOOD          2
  IN_MODE           2
  STATED_IN         2
  HAS_FEATURE       1
  HAS_MANUAL        1
```

**The neighborhood of the appliance.** Start from the Toaster Oven 100 and follow every relationship in either direction.
You get its feature, its manual, the two instructions that point at it, and one gray `Alias` node, the lowercase spelling
"toaster oven 100" that the question matcher uses to find the appliance. This is how you answer "what do we know about
this appliance?" in Neo4j: one starting node and one hop.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-appliance-dark.png">
    <img src="images/walkthrough/browser-appliance-light.png" alt="Neo4j Browser showing everything one hop from the Toaster Oven 100 appliance node: its timer feature, its manual, an alias node and the two use instructions that point at it." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-appliance.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-appliance -->
```text
Nodes drawn: 6
  UseInstruction    2
  Alias             1
  Appliance         1
  Feature           1
  Manual            1
Relationships drawn: 5
  FOR_APPLIANCE     2
  HAS_FEATURE       1
  HAS_MANUAL        1
  NAMES             1
```

**One instruction and its evidence.** A use instruction names the passage that proves it in its `passage_id` property.
The query reads the instruction's paths and then looks up that passage by the property. Look closely: the yellow passage
node floats **on its own, with no line to the instruction**. That is on purpose and worth knowing. The link between a
fact and its evidence is a property, not a relationship, because the passage text lives in the full-text index and the
graph holds only the key. The table below the picture shows the join from the same data.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-instruction-evidence-dark.png">
    <img src="images/walkthrough/browser-instruction-evidence-light.png" alt="Neo4j Browser showing the Wire rack use instruction with its appliance, food, mode and manual, and one separate yellow passage node for table row 1 that has no relationship line to the instruction." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-instruction-evidence.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-instruction-evidence -->
```text
Nodes drawn: 6
  Appliance         1
  Food              1
  Manual            1
  Mode              1
  Passage           1
  UseInstruction    1
Relationships drawn: 4
  FOR_APPLIANCE     1
  FOR_FOOD          1
  IN_MODE           1
  STATED_IN         1
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-evidence-table-dark.png">
    <img src="images/walkthrough/browser-evidence-table-light.png" alt="Neo4j Browser table result joining the Wire rack use instruction to its passage by passage_id. The columns are assertion, passage_id, temperature 200 C and the full passage text." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-evidence-table.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-evidence-table -->
```text
Rows returned: 1
```

**The schema.** `CALL db.schema.visualization()` is Neo4j's own picture of which labels exist and how they connect. Here it
shows the model from 6.1 plus the lookup and bookkeeping labels the system adds: `Alias` (names and spellings that
point to a food, mode or appliance), the release registry, and the passages. The `Passage` node sits apart from the
graph for the reason above.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-schema-dark.png">
    <img src="images/walkthrough/browser-schema-light.png" alt="Neo4j Browser schema view from db.schema.visualization. Nodes for Appliance, Feature, Manual, UseInstruction, Food, Mode and Alias are connected by their relationship types. Passage, Release, ActivePointer, ReleaseEvent and the artifact labels stand alone." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-schema.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-schema -->
```text
Nodes drawn: 13
  ActivePointer      1
  Alias              1
  Appliance          1
  Feature            1
  Food               1
  GraphArtifact      1
  Manual             1
  Mode               1
  Passage            1
  PassageArtifact    1
  Release            1
  ReleaseEvent       1
  UseInstruction     1
Relationships drawn: 10
  NAMES              4
  FOR_APPLIANCE      1
  FOR_FOOD           1
  HAS_FEATURE        1
  HAS_MANUAL         1
  IN_MODE            1
  STATED_IN          1
```

### 6.3 Count it with Cypher

The same graph, as text. The three queries are in `examples/walkthrough/queries/`. Run them through `cypher-shell` in the
container.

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

<!-- output: 08-cypher-counts -->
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

<!-- output: 09-cypher-facts -->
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

<!-- output: 10-cypher-relationships -->
```text
from_label, relationship, to_label, count
"UseInstruction", "FOR_APPLIANCE", "Appliance", 2
"UseInstruction", "FOR_FOOD", "Food", 2
"Appliance", "HAS_FEATURE", "Feature", 1
"Appliance", "HAS_MANUAL", "Manual", 1
"UseInstruction", "IN_MODE", "Mode", 2
"UseInstruction", "STATED_IN", "Manual", 2
```

Read the first result next to the screenshots: one appliance, one feature, three foods, two modes, one manual and two use
instructions make ten nodes. The second result is the table your reader cares about: the two settings, each with its
manual, page and row. The third shows that every instruction has exactly four outgoing links, which is what the
`graph-integrity` gate checks.

### 6.4 Indexes and constraints

Neo4j does not need a fixed schema, but it can enforce rules and speed up lookups. `./run.sh up` created them. Here is
what the database reports:

```cypher
SHOW INDEXES YIELD name, type, labelsOrTypes, properties, state
WHERE type <> 'LOOKUP'
RETURN name, type, labelsOrTypes, properties, state
ORDER BY name;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/show-indexes.cypher
```

<!-- output: 11-cypher-indexes -->
```text
name, type, labelsOrTypes, properties, state
"alias_key", "RANGE", ["Alias"], ["release_id", "kind", "key"], "ONLINE"
"appliance_key", "RANGE", ["Appliance"], ["release_id", "id"], "ONLINE"
"feature_key", "RANGE", ["Feature"], ["release_id", "id"], "ONLINE"
"food_key", "RANGE", ["Food"], ["release_id", "id"], "ONLINE"
"graph_artifact_key", "RANGE", ["GraphArtifact"], ["release_id"], "ONLINE"
"instruction_key", "RANGE", ["UseInstruction"], ["release_id", "assertion_id"], "ONLINE"
"instruction_scope", "RANGE", ["UseInstruction"], ["release_id", "region"], "ONLINE"
"manual_key", "RANGE", ["Manual"], ["release_id", "version_id"], "ONLINE"
"mode_key", "RANGE", ["Mode"], ["release_id", "id"], "ONLINE"
"passage_artifact_key", "RANGE", ["PassageArtifact"], ["release_id"], "ONLINE"
"passage_key", "RANGE", ["Passage"], ["release_id", "passage_id"], "ONLINE"
"passage_scope", "RANGE", ["Passage"], ["release_id", "doc_version_id"], "ONLINE"
"passage_text", "FULLTEXT", ["Passage"], ["text"], "ONLINE"
"pointer_name", "RANGE", ["ActivePointer"], ["name"], "ONLINE"
"release_event_seq", "RANGE", ["ReleaseEvent"], ["seq"], "ONLINE"
"release_id", "RANGE", ["Release"], ["id"], "ONLINE"
```

```cypher
SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties
RETURN name, type, labelsOrTypes, properties
ORDER BY name;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/show-constraints.cypher
```

<!-- output: 12-cypher-constraints -->
```text
name, type, labelsOrTypes, properties
"alias_key", "NODE_PROPERTY_UNIQUENESS", ["Alias"], ["release_id", "kind", "key"]
"appliance_key", "NODE_PROPERTY_UNIQUENESS", ["Appliance"], ["release_id", "id"]
"feature_key", "NODE_PROPERTY_UNIQUENESS", ["Feature"], ["release_id", "id"]
"food_key", "NODE_PROPERTY_UNIQUENESS", ["Food"], ["release_id", "id"]
"graph_artifact_key", "NODE_PROPERTY_UNIQUENESS", ["GraphArtifact"], ["release_id"]
"instruction_key", "NODE_PROPERTY_UNIQUENESS", ["UseInstruction"], ["release_id", "assertion_id"]
"manual_key", "NODE_PROPERTY_UNIQUENESS", ["Manual"], ["release_id", "version_id"]
"mode_key", "NODE_PROPERTY_UNIQUENESS", ["Mode"], ["release_id", "id"]
"passage_artifact_key", "NODE_PROPERTY_UNIQUENESS", ["PassageArtifact"], ["release_id"]
"passage_key", "NODE_PROPERTY_UNIQUENESS", ["Passage"], ["release_id", "passage_id"]
"pointer_name", "NODE_PROPERTY_UNIQUENESS", ["ActivePointer"], ["name"]
"release_event_seq", "NODE_PROPERTY_UNIQUENESS", ["ReleaseEvent"], ["seq"]
"release_id", "NODE_PROPERTY_UNIQUENESS", ["Release"], ["id"]
```

What they do:

| Name pattern | Kind | What it gives you |
|---|---|---|
| the 13 constraints (`appliance_key`, `passage_key`, `release_id` and so on) | uniqueness constraint, backed by a RANGE index | No two nodes share the same `release_id` and id, so a release cannot hold the same appliance twice. The same id *can* exist in R0001 and R0003, which is what lets two releases live side by side. |
| `instruction_scope`, `passage_scope` | RANGE index | Fast lookup of instructions by region and of passages by manual version. |
| `passage_text` | FULLTEXT index | Lucene full-text search over the passage text, used by `SEARCH` in 6.5. |

Neo4j also keeps two internal lookup indexes (one for node labels, one for relationship types), so `health` reports 18
indexes while the list above shows the 16 that you can act on.

### 6.5 Full-text search

Passages are found by words, not by graph links. This is the query shape the answering service uses (the real one, with
parameters, is in [step 7](#7-ask-questions)). It asks the `passage_text` index for passages that match `bagel OR toast`
inside release R0001. The score is Lucene's relevance score: the more of the query's words a passage has, and the rarer
they are, the higher it ranks.

```cypher
CYPHER 25
MATCH (p:Passage)
SEARCH p IN (FULLTEXT INDEX passage_text FOR 'bagel OR toast' LIMIT 10) SCORE AS score
WHERE p.release_id = 'R0001'
RETURN p.passage_id AS passage, round(score, 3) AS score, p.kind AS kind
ORDER BY score DESC, passage;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/fulltext-search.cypher
```

<!-- output: 14-cypher-search -->
```text
passage, score, kind
"MAN-100@1:p2:s1", 0.807, "section"
"MAN-100@1:p2:t1:r1", 0.721, "table_row"
"MAN-100@1:p2:t1:r2", 0.682, "table_row"
"MAN-100@1:p2:s2", 0.314, "section"
```

The top hit is the whole "Cooking guide" section. The next two are the table rows for Bagel, one per shelf. The cleaning
section does not appear because it contains neither word. The screenshot shows the same search with a short preview of
each passage's text.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-search-dark.png">
    <img src="images/walkthrough/browser-search-light.png" alt="Neo4j Browser table result for the full-text search bagel OR toast in release R0001. Four passages are listed with scores from 0.807 down to 0.314, their kinds and the first characters of their text." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-search.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-search -->
```text
Rows returned: 4
```

### 6.6 Where the live release is recorded

Which release readers see is stored in the graph too, in two small registry nodes: a `Release` per build and one
`ActivePointer`. This query lists the releases and shows which one the pointer names. Right now there is only R0001.

```cypher
MATCH (r:Release)
OPTIONAL MATCH (ptr:ActivePointer {name: 'active', release_id: r.id})
RETURN r.id AS release, r.dataset AS dataset, r.status AS status, ptr IS NOT NULL AS readers_use_it
ORDER BY release;
MATCH (ptr:ActivePointer {name: 'active'})
RETURN ptr.release_id AS active_release, ptr.previous_release_id AS previous_release;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/release-pointer.cypher
```

<!-- output: 13-cypher-pointer-before -->
```text
release, dataset, status, readers_use_it
"R0001", "toaster-v1", "active", TRUE
active_release, previous_release
"R0001", NULL
```

[Step 9](#9-a-new-manual-version-a-bad-release-then-a-good-one) shows how this changes.

**Limits.** Each picture draws only the nodes its query returns, so a larger graph needs a limit or a filter in the query. The counts under a picture are of that picture; the counts of the whole database are in [6.3](#63-count-it-with-cypher).

## 7. Ask questions

**In:** A question in words, and the live release R0001. **Out:** A cited answer with the evidence check shown field by field.

Previous: [6. Look at the graph](#6-look-at-the-graph). Next: [8. A question that is refused, and one that is flagged](#8-a-question-that-is-refused-and-one-that-is-flagged).

Each `ask` goes through the same stages: the graph picks the facts, the passage store finds the exact manual text, a
support check compares the two, and only then is the answer printed with its citation. The picture shows the full path
for the question in this step, including the places where it can stop early.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/question-flow-dark.svg">
    <img src="images/question-flow-light.svg" alt="How one question is answered. Neo4j pins the active release, matches names, looks up the graph and searches the passage text. The application reads the question, checks that the passage supports the graph fact, and writes a cited answer. A question can stop early with a status: evidence unavailable, unsupported question, unknown or ambiguous name, no extracted assertion, withheld, or needs context." width="900">
  </picture>
</p>

**A "which" question.** The graph answers it. There are two facts, one per accessory, and no temperature is asked for.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode?"
```

<!-- output: 15-ask-which -->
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

<!-- output: 16-ask-needs-context -->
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

<p align="center">
  <img src="images/walkthrough/term-ask-answered.svg" alt="Terminal snapshot of the answered question. Status answered for release R0001. One supported finding, Toaster Oven 100 at 200 C on the wire rack with a 3 to 4 minute cook time and a citation to MAN-100@1 page 2, Cooking guide, row 1." width="900">
</p>

<details>
<summary>The same output as text</summary>

<!-- output: 17-ask-answered -->
```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

</details>

### 7.1 The evidence check, field by field

`--json` prints the same answer as data: the fact, the passage that was quoted, and the result of the support check.
`"supported": true` with no failures is what allowed the answer to be printed.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack" --json
```

<details>
<summary>The full JSON result</summary>

<!-- output: 18-ask-json -->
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

What each part means:

| Field | What it holds | Real value in this run |
|---|---|---|
| `status` | One of eight answer statuses. | `answered` |
| `release_id` | The release this answer was pinned to, so one answer never mixes two versions. | `R0001` |
| `temperature_requested` | Whether the question asked for a number. | `true` |
| `findings[].instruction` | The fact from the graph, copied from the `UseInstruction` node. | 200 °C, Wire rack, `3 to 4 minutes`, region `EU` |
| `findings[].instruction.assertion_id` | A stable id made from the content of the row. | `UI-ff78d72ed11a6d95` |
| `findings[].instruction.food_mention`, `mode_mention` | The words as the manual wrote them, next to the ids from the vocabulary. | `Bagel`, `Toast`, `FOOD-BAGEL`, `MODE-TOAST` |
| `findings[].instruction.qualifiers` | Footnotes tied to this row. | `F1`: "Put the bagel halves in with the cut side up." |
| `findings[].instruction.extraction_run` | Which extractor wrote the fact. | `rules-v1` |
| `findings[].instruction.evidence` | The address of the source row, plus the SHA-256 of the manual file it was read from. | `MAN-100@1`, page 2, row 1 |
| `findings[].instruction.passage_id` | The key of the passage that must prove the fact. | `MAN-100@1:p2:t1:r1` |
| `findings[].support` | The result of the support check. | `supported: true`, `failures: []` |
| `findings[].citation` and `citations[]` | The quote that is shown to the reader, with its address. | the table row text |
| `withheld`, `missing_context`, `candidates`, `notes` | Empty on an answer. They fill up when the status is something else. | all empty here |
| `unchecked_sources` | What the system did not look at, said out loud. | other documents a manual refers to |

The passage id `MAN-100@1:p2:t1:r1` reads left to right: manual `MAN-100`, version `1`, page `2`, table `1`, row `1`.
That is why a citation can always be checked by a person.

### 7.2 The Neo4j queries behind one answer

`ask --trace` prints the answer and then every Neo4j query that the question ran, with its parameters and how many rows
came back. It records them from the real driver, so nothing is reconstructed. This question ran **eight** queries.

```bash
./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack" --trace
```

| # | What it does | Rows |
|---|---|---|
| 1 | Reads the `ActivePointer` and the `Release` it names. This pins the release for the whole question. | 1 |
| 2, 3 | Checks that the release has its `GraphArtifact` and `PassageArtifact`, so a half-built release is never read. | 1 each |
| 4, 5 | Turns the words "bagel" and "toast" into ids, through `Alias` nodes. | 1 each |
| 6 | The graph lookup: instructions for this food and mode in this region. | 2 |
| 7 | Full-text search for the passages around the fact. | 5 |
| 8 | Reads the appliance name for the finding. | 1 |

**Queries 4 and 5: resolve the names.** The question says "Bagel" and "Toast". The vocabulary gives each food and mode
an id and a set of spellings. An `Alias` node, keyed by a lowercase spelling, points at the entity it names. If no alias
matches, the answer is `unknown_name`. If more than one does, it is `ambiguous_name`. The code, and the real call for
"bagel":

<!-- source: kg_poc.adapters.neo4j_graph:_FIND_ENTITIES -->
```cypher
MATCH (a:Alias {release_id: $rel, kind: $kind, key: $key})-[:NAMES]->(e)
RETURN e.id AS id, e.name AS name, coalesce(e.aliases, []) AS aliases
ORDER BY id
```

<!-- trace: 4 -->
```text
MATCH (a:Alias {release_id: $rel, kind: $kind, key: $key})-[:NAMES]->(e) RETURN e.id AS id, e.name AS name, coalesce(e.aliases, []) AS aliases ORDER BY id
parameters: {"rel": "R0001", "kind": "Food", "key": "bagel"}
rows: 1
  {"id": "FOOD-BAGEL", "name": "Bagel", "aliases": []}
```

**Query 6: follow the links.** This is the part a graph database is for. Starting from the food and the mode, one
statement walks to every instruction that has that food and that mode, then confirms each one still points to a real
appliance and manual. `$region` is optional: `NULL` means "any region".

<!-- source: kg_poc.adapters.neo4j_graph:_FIND_GUIDANCE -->
```cypher
MATCH (u:UseInstruction {release_id: $rel})-[:FOR_FOOD]->(:Food {release_id: $rel, id: $food})
MATCH (u)-[:IN_MODE]->(:Mode {release_id: $rel, id: $mode})
MATCH (u)-[:FOR_APPLIANCE]->(:Appliance {release_id: $rel})
MATCH (u)-[:STATED_IN]->(:Manual {release_id: $rel})
WHERE $region IS NULL OR u.region = $region
RETURN properties(u) AS u ORDER BY u.appliance_id, toLower(u.accessory), u.page, u.row
```

Two rows came back, one for each shelf. The accessory is not in this query. The service keeps the Wire rack row
afterward, which is why the answer has one finding. The parameters and row count, as they were recorded (each row is the
whole instruction, shown in full in the JSON above):

<!-- trace: 6 summary -->
```text
parameters: {"rel": "R0001", "food": "FOOD-BAGEL", "mode": "MODE-TOAST", "region": "EU"}
rows: 2
```

**Query 7: find the words.** For the one remaining fact, the service builds a search from what the fact says, "Bagel
Toast 200 °C Wire rack", and asks the full-text index. It searches only inside the fact's own manual version
(`$docs`) and release (`$rel`). Then it looks for the passage whose id is the one the fact named.

<!-- source: kg_poc.adapters.neo4j_passages:_SEARCH -->
```cypher
CYPHER 25
MATCH (p:Passage)
SEARCH p IN (FULLTEXT INDEX passage_text FOR $q LIMIT $top_k) SCORE AS score
WHERE p.release_id = $rel AND ($docs IS NULL OR p.doc_version_id IN $docs)
RETURN properties(p) AS p, score
ORDER BY score DESC, p.passage_id
LIMIT $limit
```

<!-- trace: 7 summary -->
```text
parameters: {"q": "\"200\" OR \"bagel\" OR \"c\" OR \"rack\" OR \"toast\" OR \"wire\"", "rel": "R0001", "docs": ["MAN-100@1"], "limit": 5, "top_k": 10000}
rows: 5
```

Notice the search text in `q`. The unit `°C` was cut into the word `c`, which is a weak search term. The search still
finds the right passage because the other words are strong, but it is a real quirk of the keyword approach, and it is
listed under [the limits](#13-what-this-shows). Five passages came back (the "Cooking guide" section, the three table
rows and the "Recipes in testing" section). The support check then asks one question of the passage the fact named:
does its text state the same food, mode, temperature, unit and accessory? Here it does, so the answer is printed. If a
stale or wrong passage had been indexed, the answer would have been withheld instead (see [step 9](#9-a-new-manual-version-a-bad-release-then-a-good-one)).

<details>
<summary>The full trace, exactly as printed</summary>

<!-- output: 19-ask-trace -->
```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.

Neo4j queries run for this question: 8

[1]
MATCH (p:ActivePointer {name: 'active'}) MATCH (r:Release {id: p.release_id}) RETURN properties(r) AS r
parameters: {}
rows: 1
  {"r": {"schema_version": "manual-slice/1", "documents_json": "{\"MAN-100@1\": \"16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927\"}", "graph_artifact": "neo4j-graph:R0001", "passage_artifact": "neo4j-fulltext:R0001", "created_at": "2026-12-01T04:37:34+00:00", "id": "R0001", "dataset": "toaster-v1", "counts_json": "{\"held_for_review\": 1, \"instructions\": 2, \"passages\": 7, \"unsupported\": 0}", "status": "active"}}

[2]
MATCH (g:GraphArtifact {release_id: $rel}) RETURN count(g) > 0 AS ok
parameters: {"rel": "R0001"}
rows: 1
  {"ok": true}

[3]
MATCH (a:PassageArtifact {release_id: $rel}) RETURN count(a) > 0 AS ok
parameters: {"rel": "R0001"}
rows: 1
  {"ok": true}

[4]
MATCH (a:Alias {release_id: $rel, kind: $kind, key: $key})-[:NAMES]->(e) RETURN e.id AS id, e.name AS name, coalesce(e.aliases, []) AS aliases ORDER BY id
parameters: {"rel": "R0001", "kind": "Food", "key": "bagel"}
rows: 1
  {"id": "FOOD-BAGEL", "name": "Bagel", "aliases": []}

[5]
MATCH (a:Alias {release_id: $rel, kind: $kind, key: $key})-[:NAMES]->(e) RETURN e.id AS id, e.name AS name, coalesce(e.aliases, []) AS aliases ORDER BY id
parameters: {"rel": "R0001", "kind": "Mode", "key": "toast"}
rows: 1
  {"id": "MODE-TOAST", "name": "Toast", "aliases": []}

[6]
MATCH (u:UseInstruction {release_id: $rel})-[:FOR_FOOD]->(:Food {release_id: $rel, id: $food}) MATCH (u)-[:IN_MODE]->(:Mode {release_id: $rel, id: $mode}) MATCH (u)-[:FOR_APPLIANCE]->(:Appliance {release_id: $rel}) MATCH (u)-[:STATED_IN]->(:Manual {release_id: $rel}) WHERE $region IS NULL OR u.region = $region RETURN properties(u) AS u ORDER BY u.appliance_id, toLower(u.accessory), u.page, u.row
parameters: {"rel": "R0001", "food": "FOOD-BAGEL", "mode": "MODE-TOAST", "region": "EU"}
rows: 2
  {"u": {"appliance_id": "TO-100", "release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "temperature_value": 190.0, "assertion_id": "UI-f5f44eba55d6a356", "passage_id": "MAN-100@1:p2:t1:r2", "section": "Cooking guide", "food_id": "FOOD-BAGEL", "qualifier_texts": [], "food_mention": "Bagel", "cook_time": "4 to 5 minutes", "qualifier_markers": [], "temperature_text": "190", "unit": "°C", "mode_id": "MODE-TOAST", "extraction_run": "rules-v1", "page": 2, "row": 2, "region": "EU", "accessory": "Crumb tray", "mode_mention": "Toast"}}
  {"u": {"appliance_id": "TO-100", "release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "temperature_value": 200.0, "assertion_id": "UI-ff78d72ed11a6d95", "passage_id": "MAN-100@1:p2:t1:r1", "section": "Cooking guide", "food_id": "FOOD-BAGEL", "qualifier_texts": ["Put the bagel halves in with the cut side up."], "food_mention": "Bagel", "cook_time": "3 to 4 minutes", "qualifier_markers": ["F1"], "temperature_text": "200", "unit": "°C", "mode_id": "MODE-TOAST", "extraction_run": "rules-v1", "page": 2, "row": 1, "region": "EU", "accessory": "Wire rack", "mode_mention": "Toast"}}

[7]
CYPHER 25 MATCH (p:Passage) SEARCH p IN (FULLTEXT INDEX passage_text FOR $q LIMIT $top_k) SCORE AS score WHERE p.release_id = $rel AND ($docs IS NULL OR p.doc_version_id IN $docs) RETURN properties(p) AS p, score ORDER BY score DESC, p.passage_id LIMIT $limit
parameters: {"q": "\"200\" OR \"bagel\" OR \"c\" OR \"rack\" OR \"toast\" OR \"wire\"", "rel": "R0001", "docs": ["MAN-100@1"], "limit": 5, "top_k": 10000}
rows: 5
  {"p": {"release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "kind": "section", "passage_id": "MAN-100@1:p2:s1", "section": "Cooking guide", "page": 2, "text": "Cooking guide. Use the settings in this table. | Food | Mode | Temperature | Unit | Cook time | Accessory | Notes | |---|---|---|---|---|---|---| | Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 | | Bagel | Toast | 190 | °C | 4 to 5 minutes | Crumb tray | | | Frozen pizza | Bake | 425 | °F | 12 to 15 minutes | Wire rack | | F1: Put the bagel halves in with the cut side up."}, "score": 2.4948527812957764}
  {"p": {"release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "kind": "table_row", "passage_id": "MAN-100@1:p2:t1:r1", "section": "Cooking guide", "row": 1, "page": 2, "text": "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 200; Unit: °C; Cook time: 3 to 4 minutes; Accessory: Wire rack; Notes: F1. Footnotes: F1: Put the bagel halves in with the cut side up."}, "score": 2.226640462875366}
  {"p": {"release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "kind": "table_row", "passage_id": "MAN-100@1:p2:t1:r2", "section": "Cooking guide", "row": 2, "page": 2, "text": "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 190; Unit: °C; Cook time: 4 to 5 minutes; Accessory: Crumb tray; Notes: ."}, "score": 1.0840084552764893}
  {"p": {"release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "kind": "table_row", "passage_id": "MAN-100@1:p2:t1:r3", "section": "Cooking guide", "row": 3, "page": 2, "text": "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Frozen pizza; Mode: Bake; Temperature: 425; Unit: °F; Cook time: 12 to 15 minutes; Accessory: Wire rack; Notes: ."}, "score": 0.7933575510978699}
  {"p": {"release_id": "R0001", "sha256": "16fecce4a0ca4d149cb1ae6cfa91dbe1bd3cb144c659cb4394de0dd745477927", "doc_version_id": "MAN-100@1", "kind": "section", "passage_id": "MAN-100@1:p2:s2", "section": "Recipes in testing", "page": 2, "text": "Recipes in testing. Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet."}, "score": 0.3140634000301361}

[8]
MATCH (p:Appliance {release_id: $rel, id: $id}) RETURN p.name AS name
parameters: {"rel": "R0001", "id": "TO-100"}
rows: 1
  {"name": "Toaster Oven 100"}
```

</details>

### 7.3 A "what does it say" question

The graph picks the manual (Toaster Oven 100, version 1) and the passage store returns the cleaning passage from that
manual only.

```bash
./run.sh ask "What does the Toaster Oven 100 manual say about cleaning?"
```

<!-- output: 20-ask-cleaning -->
```text
Q: What does the Toaster Oven 100 manual say about cleaning?
Status: answered (release R0001)
Passages:
  - <MAN-100@1 p.1 (Cleaning)> Cleaning. Unplug the oven and let it cool. Empty the crumb tray after every use. Wipe the inside with a damp cloth.
Note: Passages are quoted from MAN-100@1 only (scoped by the graph).
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

### 7.4 Follow one document end to end

Every step above used a piece of the same document. This section puts the pieces side by side, so you can follow one
fact from a file you could open in a text editor to the sentence in the answer, and back. The identifiers, line numbers
and scores below were saved from the real run. None was typed in.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/document-trace-dark.svg">
    <img src="images/document-trace-light.svg" alt="One document, end to end. Build once: the manual file MAN-100@1, the passage for row 1, the rows checked with one held, the use instruction, and release R0001 with all six gates passed. Ask every time: a question for EU and Wire rack, the graph hit, the passage hit, the evidence check, and a cited answer that points back to lines 17 and 21 of the manual." width="980">
  </picture>
</p>

Boxes 1 to 5 happen once, when a release is built. Boxes 6 to 10 happen on every question. The dashed arrow is the point
of the design: the answer is not the end, because it names the exact lines of the manual that back it.

Two more Cypher queries show the pieces with their real identifiers. The first lists every passage of the release.

```cypher
MATCH (p:Passage {release_id: 'R0001'})
RETURN p.passage_id AS passage, p.kind AS kind, p.page AS page,
       p.section AS section, p.row AS row, p.text AS text
ORDER BY passage;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/passages.cypher
```

<!-- output: 09a-cypher-passages -->
```text
passage, kind, page, section, row, text
"MAN-100@1:p1:s1", "section", 1, "Toaster Oven 100 user manual", NULL, "Toaster Oven 100 user manual. Appliance: Toaster Oven 100 Document: MAN-100, version 1, region EU Made-up manual for a proof of concept. It is not a real appliance."
"MAN-100@1:p1:s2", "section", 1, "Cleaning", NULL, "Cleaning. Unplug the oven and let it cool. Empty the crumb tray after every use. Wipe the inside with a damp cloth."
"MAN-100@1:p2:s1", "section", 2, "Cooking guide", NULL, "Cooking guide. Use the settings in this table. | Food | Mode | Temperature | Unit | Cook time | Accessory | Notes | |---|---|---|---|---|---|---| | Bagel | Toast | 200 | °C | 3 to 4 minutes | Wire rack | F1 | | Bagel | Toast | 190 | °C | 4 to 5 minutes | Crumb tray | | | Frozen pizza | Bake | 425 | °F | 12 to 15 minutes | Wire rack | | F1: Put the bagel halves in with the cut side up."
"MAN-100@1:p2:s2", "section", 2, "Recipes in testing", NULL, "Recipes in testing. Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet."
"MAN-100@1:p2:t1:r1", "table_row", 2, "Cooking guide", 1, "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 200; Unit: °C; Cook time: 3 to 4 minutes; Accessory: Wire rack; Notes: F1. Footnotes: F1: Put the bagel halves in with the cut side up."
"MAN-100@1:p2:t1:r2", "table_row", 2, "Cooking guide", 2, "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 190; Unit: °C; Cook time: 4 to 5 minutes; Accessory: Crumb tray; Notes: ."
"MAN-100@1:p2:t1:r3", "table_row", 2, "Cooking guide", 3, "Cooking guide table (Cooking guide), manual MAN-100@1. Food: Frozen pizza; Mode: Bake; Temperature: 425; Unit: °F; Cook time: 12 to 15 minutes; Accessory: Wire rack; Notes: ."
```

The second follows each published fact to the nodes it is joined to, with their ids.

```cypher
MATCH (u:UseInstruction {release_id: 'R0001'})-[:FOR_APPLIANCE]->(a),
      (u)-[:FOR_FOOD]->(f),
      (u)-[:IN_MODE]->(m),
      (u)-[:STATED_IN]->(d)
RETURN u.row AS row, u.assertion_id AS instruction, u.passage_id AS passage,
       a.id AS appliance, f.id AS food, m.id AS mode, d.version_id AS manual,
       u.temperature_text + ' ' + u.unit AS temperature, u.accessory AS accessory
ORDER BY row;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/fact-trace.cypher
```

<!-- output: 09b-cypher-fact-trace -->
```text
row, instruction, passage, appliance, food, mode, manual, temperature, accessory
1, "UI-ff78d72ed11a6d95", "MAN-100@1:p2:t1:r1", "TO-100", "FOOD-BAGEL", "MODE-TOAST", "MAN-100@1", "200 °C", "Wire rack"
2, "UI-f5f44eba55d6a356", "MAN-100@1:p2:t1:r2", "TO-100", "FOOD-BAGEL", "MODE-TOAST", "MAN-100@1", "190 °C", "Crumb tray"
```

Row 3 is not in this result, because it was held and never reached the graph. Its passage is still in the first result,
because passages are stored for every row as a lead.

**The step table.** One row for each stage between the file and the answer.

<!-- generated: trace-table -->
| # | Stage | What exists, with its real identifiers | Where you saw it |
|---|---|---|---|
| 1 | **The document** | `MAN-100@1`, sha256 `16fecce4a0ca`, 24 lines on 2 pages | `examples/walkthrough/toaster-v1/manuals/toaster-oven-100-manual-v1.md` |
| 2 | **Its passages** | 7 passages. Row 1 became `MAN-100@1:p2:t1:r1`, made from lines 17, 21 (the row and its footnote) | [the passage table below](#the-passages-of-the-document) |
| 3 | **Rows read** | 3 table rows. 2 passed. Row 3 (`MAN-100@1:p2:t1:r3`, line 19) was held: unit '°F' is not in the contract ['°C'] | step 4, `ingest-report` |
| 4 | **Graph nodes** | `UI-ff78d72ed11a6d95` (a use instruction) with `TO-100`, `FOOD-BAGEL`, `MODE-TOAST` and `MAN-100@1`. Row 2 became `UI-f5f44eba55d6a356` (Crumb tray) | [the fact trace](#74-follow-one-document-end-to-end) |
| 5 | **Graph relationships** | `UI-ff78d72ed11a6d95` FOR_APPLIANCE `TO-100`, FOR_FOOD `FOOD-BAGEL`, IN_MODE `MODE-TOAST`, STATED_IN `MAN-100@1`; and `TO-100` HAS_MANUAL `MAN-100@1` | step 6.3 |
| 6 | **The release** | `R0001`, with 2 instructions, 7 passages and 1 held row | step 5, `seed` |
| 7 | **The gates** | document-coverage pass, review-queue pass, graph-integrity pass, evidence-alignment pass, retrieval-visibility pass, golden-questions pass | step 5, `seed` |
| 8 | **A question** | "Which appliances can cook Bagel in Toast mode, and at what temperature?" with region EU and accessory Wire rack | step 7, `ask` |
| 9 | **Graph hits** | The Cypher lookup for `FOOD-BAGEL` in `MODE-TOAST` returned 2 instructions: `UI-f5f44eba55d6a356` and `UI-ff78d72ed11a6d95`. The accessory `Wire rack` leaves `UI-ff78d72ed11a6d95` | query 6 in step 7.2 |
| 10 | **Passage hit** | The instruction names `MAN-100@1:p2:t1:r1`. The full-text search also returned it, rank 2 of 5, score 2.227 | query 7 in step 7.2 |
| 11 | **Evidence check** | The passage states the same temperature, unit and accessory as the instruction: supported = true | step 7.1 |
| 12 | **The cited answer** | `Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>` | step 7 |
| 13 | **Back to the document** | The citation points to page 2, section Cooking guide, row 1: lines 17, 21 of `examples/walkthrough/toaster-v1/manuals/toaster-oven-100-manual-v1.md` | [the highlighted page](#74-follow-one-document-end-to-end) |
<!-- /generated -->

**The same document, with the evidence marked.** This is the page from the top of this document, with line numbers and
the lines the answer rests on highlighted. Yellow is the evidence the answer cites: the row on line 17 and its footnote on
line 21. Blue gives the row its meaning. Gray is the second fact, which the question's accessory leaves out. Red is the
held row.

<p align="center">
  <img src="images/walkthrough/doc-manual-evidence.svg" alt="The sample manual with line numbers. Line 17 of the cooking guide table and its footnote on line 21 are highlighted as the evidence for the answer. Lines 12 and 15 give them meaning. Line 18 is a second fact that is not used, and line 19 is held for review." width="900">
</p>

#### The passages of the document

Each passage, with the manual lines it was made from and its full text, exactly as stored in Neo4j. A section passage
holds a whole section. A row passage holds one table row and the footnote it points to.

<!-- generated: passages-table -->
| Passage id | Made from | Text, exactly as stored |
|---|---|---|
| `MAN-100@1:p1:s1` | lines 2-6 | Toaster Oven 100 user manual. Appliance: Toaster Oven 100 Document: MAN-100, version 1, region EU Made-up manual for a proof of concept. It is not a real appliance. |
| `MAN-100@1:p1:s2` | lines 8-9 | Cleaning. Unplug the oven and let it cool. Empty the crumb tray after every use. Wipe the inside with a damp cloth. |
| `MAN-100@1:p2:s1` | lines 12-21 | Cooking guide. Use the settings in this table. \| Food \| Mode \| Temperature \| Unit \| Cook time \| Accessory \| Notes \| \|---\|---\|---\|---\|---\|---\|---\| \| Bagel \| Toast \| 200 \| °C \| 3 to 4 minutes \| Wire rack \| F1 \| \| Bagel \| Toast \| 190 \| °C \| 4 to 5 minutes \| Crumb tray \| \| \| Frozen pizza \| Bake \| 425 \| °F \| 12 to 15 minutes \| Wire rack \| \| F1: Put the bagel halves in with the cut side up. |
| `MAN-100@1:p2:s2` | lines 23-24 | Recipes in testing. Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet. |
| `MAN-100@1:p2:t1:r1` | lines 17, 21 | Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 200; Unit: °C; Cook time: 3 to 4 minutes; Accessory: Wire rack; Notes: F1. Footnotes: F1: Put the bagel halves in with the cut side up. |
| `MAN-100@1:p2:t1:r2` | line 18 | Cooking guide table (Cooking guide), manual MAN-100@1. Food: Bagel; Mode: Toast; Temperature: 190; Unit: °C; Cook time: 4 to 5 minutes; Accessory: Crumb tray; Notes: . |
| `MAN-100@1:p2:t1:r3` | line 19 | Cooking guide table (Cooking guide), manual MAN-100@1. Food: Frozen pizza; Mode: Bake; Temperature: 425; Unit: °F; Cook time: 12 to 15 minutes; Accessory: Wire rack; Notes: . |
<!-- /generated -->

**In the graph.** Drawn in [6.2](#62-the-graph-in-neo4j-browser): the instruction and the passage that prove an answer.

**Limits.** The router and the writer are rule-based by default. A question phrased with words the sample does not use can be declined even when the manual has the answer.

## 8. A question that is refused, and one that is flagged

**In:** Two questions that the published facts do not fully support. **Out:** A refusal that says why, and an answer that carries a warning.

Previous: [7. Ask questions](#7-ask-questions). Next: [9. A new manual version: a bad release, then a good one](#9-a-new-manual-version-a-bad-release-then-a-good-one).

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

<p align="center">
  <img src="images/walkthrough/term-ask-refused.svg" alt="Terminal snapshot of a refused question about Waffle. Status no_extracted_assertion for release R0001. No finding is stated. A Passages section lists the recipes in testing passage as a lead, and notes say this is not evidence that the manual has no such instruction." width="900">
</p>

<details>
<summary>The same output as text</summary>

<!-- output: 21-ask-no-evidence -->
```text
Q: Which appliances can cook Waffle in Toast mode?
Status: no_extracted_assertion (release R0001)
Passages:
  - <MAN-100@1 p.2 (Recipes in testing)> Recipes in testing. Waffle in Toast mode is still being tested. This manual gives no setting for Waffle yet.
Note: No matching extracted assertion was found in this release. That is not evidence that the manual has no such instruction.
Note: Document search found 1 passage(s) naming both; they are leads for review, not a supported answer.
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

</details>

**A row that was held for review.** Row 3 (Frozen pizza at 425 °F) failed the contract in step 4, so it never reached
the graph. The question gets the same refusal, and the held row appears only as a lead. A reader can see the 425 °F
text, but the system does not state it as a supported setting.

```bash
./run.sh ask "Which appliances can cook Frozen pizza in Bake mode?"
```

<!-- output: 22-ask-held-row -->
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

**In the graph.** Not applicable: asking only reads the graph and writes nothing.

**Limits.** A refusal is only as good as the checks behind it. The router is rule-based, so an unusual phrasing is declined rather than guessed.

## 9. A new manual version: a bad release, then a good one

**In:** The version 2 manual: first with a stale temperature, then fixed. **Out:** R0002 fails the gates and stays out; R0003 passes and becomes the live release.

Previous: [8. A question that is refused, and one that is flagged](#8-a-question-that-is-refused-and-one-that-is-flagged). Next: [10. Roll back](#10-roll-back).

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

<p align="center">
  <img src="images/walkthrough/term-release-fail.svg" alt="Terminal snapshot of the failed build. Release R0002 is built from manual version 2 with a stale temperature. The evidence alignment and golden questions gates fail, the other four pass, and the release is not activated." width="900">
</p>

<details>
<summary>The same output as text</summary>

<!-- output: 23-release-build-bad -->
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

</details>

The command exits with status 1. `evidence-alignment` found a fact whose passage does not state its temperature, and
`golden-questions` found that a reviewed question now comes back `withheld`. Both gates block, so R0002 does not go
live and readers stay on R0001.

```bash
./run.sh release list
```

<!-- output: 24-release-list-after-bad -->
```text
release  status     created_at                 dataset
R0001    active     2026-12-01T04:37:34+00:00  toaster-v1
R0002    failed     2026-12-01T04:41:30+00:00  toaster-v2 (faults: stale-temperature:TO-100:200)
```

R0002 is recorded as `failed`, and R0001 is still the active release.

Now build the same manual correctly and switch to it if it passes. The `--switch` flag is what makes it go live.

```bash
./run.sh release build examples/walkthrough/toaster-v2 --switch
```

<!-- output: 25-release-build-switch -->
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

<!-- output: 27-ask-after-switch -->
```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0003)
Supported findings:
  - Toaster Oven 100: 180 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@2 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

### 9.1 How the switch works inside Neo4j

There is no second database and nothing is copied. All three releases sit in the same Neo4j database, and every node
carries the `release_id` of the release it belongs to. What readers see is decided by **one small node**, the
`ActivePointer`. The picture shows the three releases after step 9.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/release-storage-dark.svg">
    <img src="images/release-storage-light.svg" alt="How releases are stored. One Neo4j database holds three releases side by side. Every node and passage carries its release id. R0001 is retired, R0002 failed its gates and R0003 is active. One ActivePointer node holds the id R0003 and the previous id R0001, so readers use R0003. A release event log records every change and is only ever appended to." width="900">
  </picture>
</p>

Reading the picture:

- Each `Release` registry node holds the build's metadata (dataset, status, counts, the SHA-256 of each manual).
- The graph and passages of a release are the nodes whose `release_id` matches. R0001 and R0003 do not touch each other,
  even though both contain a `UseInstruction` for the same row.
- The `ActivePointer` stores the id of the live release and the id of the previous one **as properties**. It is not
  joined to the release with a relationship. A reader's first query (query 1 in step 7.2) reads the pointer and then the
  `Release` it names.

Here is the real statement that switches the pointer. It runs inside one transaction, together with a new
`ReleaseEvent` (the audit record), so readers see either the old release or the new one and never a mix. If any part
fails, nothing changes.

<!-- source: kg_poc.adapters.neo4j_release:_ACTIVATE -->
```cypher
MATCH (new:Release {id: $id})
MERGE (p:ActivePointer {name: 'active'})
WITH new, p, p.release_id AS old
OPTIONAL MATCH (o:Release {id: old})
FOREACH (_ IN CASE WHEN o IS NOT NULL AND o.id <> $id THEN [1] ELSE [] END |
  SET o.status = 'retired', p.previous_release_id = o.id)
SET new.status = 'active', p.release_id = $id, p.switched_at = $at
RETURN old
```

In words: find the new release, find or create the one pointer, remember the old release, mark the old one `retired`,
store it as `previous_release_id`, mark the new one `active`, and point at it. Nothing is deleted. And this is the query
every question starts with, to find out which release to read:

<!-- source: kg_poc.adapters.neo4j_release:_ACTIVE -->
```cypher
MATCH (p:ActivePointer {name: 'active'})
MATCH (r:Release {id: p.release_id})
RETURN properties(r) AS r
```

The registry after the switch, from the same pointer query as in 6.6:

```cypher
MATCH (r:Release)
OPTIONAL MATCH (ptr:ActivePointer {name: 'active', release_id: r.id})
RETURN r.id AS release, r.dataset AS dataset, r.status AS status, ptr IS NOT NULL AS readers_use_it
ORDER BY release;
MATCH (ptr:ActivePointer {name: 'active'})
RETURN ptr.release_id AS active_release, ptr.previous_release_id AS previous_release;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/release-pointer.cypher
```

<!-- output: 26-cypher-pointer-after-switch -->
```text
release, dataset, status, readers_use_it
"R0001", "toaster-v1", "retired", FALSE
"R0002", "toaster-v2 (faults: stale-temperature:TO-100:200)", "failed", FALSE
"R0003", "toaster-v2", "active", TRUE
active_release, previous_release
"R0003", "R0001"
```

R0003 is active and R0001 is retired but kept. R0002 failed and was never active, so `readers_use_it` is `FALSE` for it.
The pointer remembers R0001 as the previous release. The same table as a Browser screenshot:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-registry-dark.png">
    <img src="images/walkthrough/browser-registry-light.png" alt="Neo4j Browser table of the three releases after the switch. R0001 is retired, R0002 is failed, R0003 is active and the only row where pointer_here is true." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-registry.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-registry -->
```text
Rows returned: 3
```

### 9.2 Before and after, in the graph

The same query ran twice, first when R0001 was active and then after the switch to R0003. It looks up the active
release, then draws its instructions. Two things change: the Wire rack node reads 180 instead of 200, and the manual
node reads MAN-100@2 instead of MAN-100@1.

**Before: R0001 is active (200 °C on the wire rack).**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-active-before-dark.png">
    <img src="images/walkthrough/browser-active-before-light.png" alt="Neo4j Browser graph of the active release R0001 before the switch. The Wire rack use instruction node reads 200 and the Crumb tray node reads 190, each linked to the appliance, food, mode and manual." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-active.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-active-before -->
```text
Nodes drawn: 6
  UseInstruction    2
  Appliance         1
  Food              1
  Manual            1
  Mode              1
Relationships drawn: 8
  FOR_APPLIANCE     2
  FOR_FOOD          2
  IN_MODE           2
  STATED_IN         2
```

**After: R0003 is active (180 °C on the wire rack).**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-active-after-dark.png">
    <img src="images/walkthrough/browser-active-after-light.png" alt="Neo4j Browser graph of the active release R0003 after the switch. The Wire rack use instruction node now reads 180 and the Crumb tray node still reads 190, linked to the same kinds of nodes with a version 2 manual." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-active.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-active-after -->
```text
Nodes drawn: 6
  UseInstruction    2
  Appliance         1
  Food              1
  Manual            1
  Mode              1
Relationships drawn: 8
  FOR_APPLIANCE     2
  FOR_FOOD          2
  IN_MODE           2
  STATED_IN         2
```

Only one number changed in the manual, and only that number changed in the graph. The Crumb tray node is the same 190 in
both. Because R0001 was kept, going back is cheap.

**All the releases at once.** Because every node carries its release id, you can draw several releases in one query. Each
cluster below is one release, labeled by its id. They share the database but never share a node, which is how R0001 can
stay complete while R0003 serves readers. R0002, the failed one, is there too, with the stale 200.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-releases-dark.png">
    <img src="images/walkthrough/browser-releases-light.png" alt="Neo4j Browser graph showing the use instructions of releases R0001, R0002 and R0003 as separate clusters. Each cluster has its own appliance node captioned with the release id, and the instruction captions show 200 and 190 in R0001, 200 and 190 in R0002, and 180 and 190 in R0003." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-releases.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-releases -->
```text
Nodes drawn: 18
  UseInstruction    6
  Appliance         3
  Food              3
  Manual            3
  Mode              3
Relationships drawn: 24
  FOR_APPLIANCE     6
  FOR_FOOD          6
  IN_MODE           6
  STATED_IN         6
```

**Limits.** A candidate is judged only by the six gates and the golden questions of this sample. A fault they do not test for can still go live; step 10 is the way back.

## 10. Roll back

**In:** R0003 live, with R0001 as the previous release. **Out:** R0001 live again, and R0003 retired.

Previous: [9. A new manual version: a bad release, then a good one](#9-a-new-manual-version-a-bad-release-then-a-good-one). Next: [11. Clean up](#11-clean-up).

Suppose version 2 turns out to be wrong after it went live. One command moves the pointer back to the previous
release. R0001 is still complete, so nothing has to be rebuilt. Rollback uses the same single-transaction switch as
step 9.1, pointed at `previous_release_id`.

```bash
./run.sh release rollback
```

<p align="center">
  <img src="images/walkthrough/term-rollback.svg" alt="Terminal snapshot of the rollback. The active release is R0001 again, and the same question now returns 200 C on the wire rack with a citation to MAN-100@1." width="900">
</p>

<details>
<summary>The same output as text</summary>

<!-- output: 28-release-rollback -->
```text
rolled back: active release R0001 (was R0003)
```

<!-- output: 30-ask-after-rollback -->
```text
Q: Which appliances can cook Bagel in Toast mode, and at what temperature?
Status: answered (release R0001)
Supported findings:
  - Toaster Oven 100: 200 °C, Wire rack, cook time '3 to 4 minutes', region EU [F1: Put the bagel halves in with the cut side up.]  <MAN-100@1 p.2 (Cooking guide, row 1)>
Unchecked: Separate documents a manual can refer readers to (for example accessory sheets or regional safety notices) are not indexed in this slice and were not checked.
```

</details>

The registry and the graph, after the rollback:

```cypher
MATCH (r:Release)
OPTIONAL MATCH (ptr:ActivePointer {name: 'active', release_id: r.id})
RETURN r.id AS release, r.dataset AS dataset, r.status AS status, ptr IS NOT NULL AS readers_use_it
ORDER BY release;
MATCH (ptr:ActivePointer {name: 'active'})
RETURN ptr.release_id AS active_release, ptr.previous_release_id AS previous_release;
```

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/walkthrough/queries/release-pointer.cypher
```

<!-- output: 29-cypher-pointer-after-rollback -->
```text
release, dataset, status, readers_use_it
"R0001", "toaster-v1", "active", TRUE
"R0002", "toaster-v2 (faults: stale-temperature:TO-100:200)", "failed", FALSE
"R0003", "toaster-v2", "retired", FALSE
active_release, previous_release
"R0001", "R0003"
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walkthrough/browser-active-before-dark.png">
    <img src="images/walkthrough/browser-active-before-light.png" alt="Neo4j Browser graph of the active release after the rollback. The release is R0001 again and the Wire rack use instruction node reads 200, the same picture as before the switch in 9.2." width="900">
  </picture>
</p>

Query `examples/walkthrough/queries/view-active.cypher`, and what it returns, counted from the same query:

<!-- output: view-counts-active-rollback -->
```text
Nodes drawn: 6
  UseInstruction    2
  Appliance         1
  Food              1
  Manual            1
  Mode              1
Relationships drawn: 8
  FOR_APPLIANCE     2
  FOR_FOOD          2
  IN_MODE           2
  STATED_IN         2
```

The answer is back to 200 °C, cited to `MAN-100@1`. Notice what the pointer did: R0003 is now `previous_release_id`, so a
second rollback would go forward again. The pointer remembers one step, not a stack. The list and the history show
everything that happened. The history is append-only, so it is also the audit trail.

```bash
./run.sh release list
```

<!-- output: 31-release-list -->
```text
release  status     created_at                 dataset
R0001    active     2026-12-01T04:37:34+00:00  toaster-v1
R0002    failed     2026-12-01T04:41:30+00:00  toaster-v2 (faults: stale-temperature:TO-100:200)
R0003    retired    2026-12-01T04:41:34+00:00  toaster-v2
```

```bash
./run.sh release history
```

<!-- output: 32-release-history -->
```text
2026-12-01T04:37:34+00:00  registered        R0001  toaster-v1
2026-12-01T04:37:39+00:00  status:validated  R0001  document-coverage=ok; review-queue=ok; graph-integrity=ok; evidence-alignment=ok; retrieval-visibility=ok; golden-questions=ok
2026-12-01T04:37:39+00:00  activated         R0001  previous=None
2026-12-01T04:41:30+00:00  registered        R0002  toaster-v2 (faults: stale-temperature:TO-100:200)
2026-12-01T04:41:31+00:00  status:failed     R0002  document-coverage=ok; review-queue=ok; graph-integrity=ok; evidence-alignment=FAIL; retrieval-visibility=ok; golden-questions=FAIL
2026-12-01T04:41:34+00:00  registered        R0003  toaster-v2
2026-12-01T04:41:35+00:00  status:validated  R0003  document-coverage=ok; review-queue=ok; graph-integrity=ok; evidence-alignment=ok; retrieval-visibility=ok; golden-questions=ok
2026-12-01T04:41:35+00:00  activated         R0003  previous=R0001
2026-12-01T04:42:54+00:00  activated         R0001  previous=R0003
```

The failed release R0002 has no use any more. `discard` removes its graph and passage artifacts and keeps its record.

```bash
./run.sh release discard R0002
```

<!-- output: 33-release-discard -->
```text
discarded artifacts of R0002
```

```bash
./run.sh status
```

<!-- output: 34-status -->
```text
NAME                   IMAGE                                                                                                      COMMAND                  SERVICE   CREATED         STATUS                   PORTS
kg-neo4j-poc-neo4j-1   neo4j:2026.10.2-community-trixie@sha256:eedb3acecd599df040cc3eef195f7b2bc723876b12dbef87de470989a3104bf0   "tini -g -- /startup…"   neo4j     5 minutes ago   Up 5 minutes (healthy)   127.0.0.1:17474->7474/tcp, 127.0.0.1:17687->7687/tcp
release  status     created_at                 dataset
R0001    active     2026-12-01T04:37:34+00:00  toaster-v1
R0002    discarded  2026-12-01T04:41:30+00:00  toaster-v2 (faults: stale-temperature:TO-100:200)
R0003    retired    2026-12-01T04:41:34+00:00  toaster-v2
```

**Limits.** A rollback moves the pointer to the previous release only. It rebuilds nothing and deletes nothing: the retired release stays in the registry.

## 11. Clean up

**In:** The running demo database. **Out:** Containers stopped and the demo data removed. The repository is unchanged.

Previous: [10. Roll back](#10-roll-back). Next: [12. All steps at a glance](#12-all-steps-at-a-glance).

`down` stops the containers and keeps the data. `reset` also deletes the data volume.

```bash
./run.sh down
```

<!-- output: 35-down -->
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

<!-- output: 36-reset -->
```text
 Volume kg-neo4j-poc_neo4j-data Removing 
 Volume kg-neo4j-poc_neo4j-data Removed 
```

To get back to the larger demo, run `./run.sh up` and `./run.sh demo`.

**In the graph.** Not applicable: the step deletes the graph.

**Limits.** `./run.sh reset` removes the data of this project in Docker, so back it up first if you want to keep it. The larger demo is rebuilt with `./run.sh up` and `./run.sh demo`.

## 12. All steps at a glance

| # | Command | What it shows |
|---|---|---|
| 1 | `./run.sh reset`, `./run.sh up` | a clean Neo4j with constraints and indexes |
| 2 | `./run.sh health` | not ready until a release is live |
| 3 | `./run.sh ingest-report examples/walkthrough/toaster-v1` | extraction and the held row, no database needed |
| 4 | `./run.sh seed examples/walkthrough/toaster-v1` | build, six gates, release R0001 goes live |
| 5 | Cypher queries and Neo4j Browser | the graph, the schema, the full-text index, the release pointer, and every passage and fact with its real id |
| 6 | `./run.sh ask ...` (three forms) | graph lookup, passage retrieval, evidence check, cited answer |
| 7 | `./run.sh ask ... --json` and `--trace` | the support check itself, and the eight real Neo4j queries |
| 8 | `./run.sh ask ...` for Waffle and Frozen pizza | refused or flagged instead of guessed |
| 9 | `./run.sh release build ... --fault ...` | a bad candidate is stopped by two gates |
| 10 | `./run.sh release build ... --switch` | a good candidate goes live, answers change |
| 11 | `./run.sh release rollback` | answers return to the previous release |
| 12 | `./run.sh release list`, `history`, `discard`, `status` | the record of what happened |
| 13 | `./run.sh down`, `./run.sh reset` | stop, then delete everything |

To regenerate every output, screenshot and snapshot on this page from a clean database, run
`scripts/capture_walkthrough.sh`. It deletes the demo data first. A test keeps this page identical to the saved files in
`examples/walkthrough/output/` and checks that every query shown here is the one the code runs.

## 13. What this shows

You have now seen the whole path: a manual in, a checked release live, a question answered or refused, a bad release
stopped, a rollback. This section says what that proves, and just as important, what it does not.

### 13.1 Advantages, and where you saw each one

| Advantage | What it means | The evidence on this page |
|---|---|---|
| One answer per context, never a blend | When a question has two correct answers, the system lists both and asks for the missing detail. | Step 7: the temperature question returned `needs_context` with 190 °C and 200 °C and asked for the accessory. |
| Every statement can be checked | The answer carries a citation down to the page and row, and the SHA-256 of the file. | Step 7.1: `MAN-100@1:p2:t1:r1` and the `evidence` block in the JSON. |
| A wrong fact is blocked, not just discouraged | A fact is printed only if its passage states the same value. The same check runs as a gate before a release can go live. | Step 9: the stale 200 °C failed `evidence-alignment` and `golden-questions`, and readers stayed on R0001. |
| Honest refusals | No fact means no answer, with the leads shown as leads. | Step 8: Waffle and Frozen pizza. |
| Safe change | The new version is built beside the live one and goes live in one transaction. | Step 9.1: the `_ACTIVATE` statement, and `release list` showing R0001 still active after the bad build. |
| Undo in one command | The previous release is kept whole, so going back is a pointer move. | Step 10: one command, and the answer returned to 200 °C. |
| An audit trail | Every registration, validation, activation and rollback is recorded and never edited. | Step 10: `release history`. |
| Connected facts are one pattern | One Cypher statement follows food, mode, appliance and manual together. | Step 7.2: query 6. Step 6.2: the neighborhood in one hop. |
| Native Neo4j features do real work | Uniqueness constraints keep keys clean, indexes keep lookups fast, and full-text search finds passages with a score. | Steps 6.4 and 6.5. |
| It can be reproduced | One script rebuilds every number, screenshot and snapshot, and tests pin this page to the saved runs. | `scripts/capture_walkthrough.sh` |

### 13.2 Limits, stated plainly

This is a proof of concept. The table describes the first slice that this page follows; the document layer lifts several of
these limits (OCR, a vector index, valid dates, a larger router), and [its own limits](document-walkthrough.md#limits-stated-plainly)
are listed on the documents walkthrough. The limits below are real, and each one is something to decide before a production use.

| Limit | What it means | What would change it |
|---|---|---|
| **A very small sample** | One appliance, two published facts. The page shows the mechanism, not scale or speed. No benchmarks are claimed. | Load a real manual set, then measure query time, build time and gate time. |
| **Rule-based extraction** | The extractor reads only pipe tables whose header matches the contract. A table laid out another way is not read. There is no language model in the extraction. | Add readers for more layouts. Keep the contract and the gates, so any new extractor is checked the same way. |
| **PDFs use the text layer only** | A scanned page with no text layer yields nothing. The first slice has no OCR; the document layer reads scans with OCR (see [flow guide 3](flow/03-content-extraction.md)). | Use the document layer's OCR and treat its output as lower trust. |
| **Two question forms** | The router understands "which appliances can cook X in Y mode" and "what does the manual say about Z". Anything else returns `unsupported_question`. | A richer router, still ending in the same support check. |
| **Keyword search, not meaning** | Passages are found by words (Lucene). "Crispy" will not find "toast". Units can become weak terms: `°C` became the term `c` in step 7.2. | Add a real embedding model and a Neo4j vector index. The document layer adds a `chunk_vec` vector index in Neo4j; the optional `file-vector` store here is a toy hashing embedder, kept to show the swap point. |
| **Units are held, not converted** | A row in °F is held for review, not turned into °C. | Add a conversion rule and a gate for it. |
| **The evidence link is a property** | A fact points at its passage by `passage_id`, not by a relationship, so you cannot walk from a fact to its text in Cypher alone (see the lone yellow node in 6.2). | Store the passage text on a node and add a relationship from the instruction to it, at the cost of moving text into the graph. |
| **Releases share one database** | Isolation depends on `release_id` being in every query. A query that forgets it would mix releases. Full-text search filters the release after the index returns up to 10,000 hits. | A test already checks that every statement is release scoped. At scale, use one database or one index per release (Enterprise edition). |
| **Neo4j Community edition** | One user database, one user with no roles, no online backup (the backup command stops the container), no cluster. Property existence and node key constraints are Enterprise only, so the contract is enforced in code, not by the database. | Move to Enterprise or AuraDB for roles, clustering, online backup and stronger constraints. |
| **One node, plain Bolt** | A single server on the loopback address with a development password. No TLS, no secrets manager. | See the production steps below. |
| **Release ids come from a count** | Two publishers working at the same moment could pick the same id. Rollback goes back one step only. | A single publisher service, or ids from a sequence. |
| **Not modeled yet** | Permissions applied before retrieval (out of scope here), validity over time (the document layer adds valid dates), withdrawal and correction of published answers, answer caches, and separate documents that a manual refers to. The last one is said out loud in `unchecked_sources`. | See the design notes. |

### 13.3 When to use this approach, and when not to

| Use it when | Do not use it when |
|---|---|
| A wrong answer costs more than no answer (safety, compliance, support for physical products). | A rough, friendly answer is good enough and an occasional miss does not matter. |
| The source is a set of documents with tables or fixed fields that you can describe by a contract. | The source is free-form prose with no repeating structure. |
| Several facts depend on context (model, region, accessory, version) and the answer must not blend them. | Questions have one stable answer and plain full-text search already finds it. |
| Each answer must point to a page and row that a person can open. | Nobody will check where an answer came from. |
| Content changes in versions, and you need to publish, check and roll back. | The content never changes, or a nightly rebuild is acceptable. |
| Relationships are the question: this appliance, this mode, this manual. | The data is a single flat table. A relational database is simpler. |

### 13.4 From proof of concept to production

The Neo4j Browser screenshots and the real queries above are the part that carries over directly. These pages describe
what else a real deployment needs:

- [What a real deployment still needs](operations.md#what-a-real-deployment-still-needs): TLS, secrets, roles, backups,
  monitoring, upgrades, sizing.
- [Not covered yet](design-notes.md#not-covered-yet): what the design leaves out and why.
- [Production readiness](reference.md#production-readiness) and [limits](reference.md#limits) in the project reference.
- [Operations guide](operations.md) for day-to-day running, and [the use case](use-case.md) for the larger demo.
- [Rollout phases, gates and the 17 open decisions](rollout.md), and [infrastructure, scaling and cost](infrastructure.md).
- [The documents walkthrough](document-walkthrough.md) and [the seven flow guides](flow/README.md) for the document layer.
- [The CLI reference](cli.md) for every command and option.
