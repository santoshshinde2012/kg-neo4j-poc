# Design notes

See also: [the use case](use-case.md), [operations guide](operations.md) and the [README](../README.md).

This file records why the example looks the way it does, what the first slice covers, what it leaves out, and the
technical findings that came up while building it.

## Why kitchen appliances and their manuals

The patterns this project demonstrates are a graph for relationship questions, passages for document questions, a
table parsed with its footnotes, and a release that is validated before it serves. The example needed to keep every
pattern intact while being something any reader understands without domain knowledge. Ovens, air fryers and their user manuals fit:

- Everyone has read a cooking guide table: food, mode, temperature, time, which accessory to use, and a footnote such
  as "Preheat the oven for 10 minutes first."
- The questions are natural and clearly split in two. "Which appliances can cook chicken wings in convection mode?"
  is a relationship question for the graph. "What does the Home Oven 600 manual say about cleaning?" is a document
  question for passages.
- A temperature depends on context in an obvious way. The same oven can list one temperature on the wire rack and
  another on a baking tray, and manuals are written per region. Asking for the accessory and the region before stating
  a temperature feels right instead of pedantic.
- Units make contract checks concrete. A row in °F when the contract is °C is easy to see as "hold for review".
- Name ambiguity is familiar: "chicken" could mean chicken wings or a whole chicken.
- Missing evidence is familiar: a manual can mention a recipe "still being tested" without giving a setting.
- Long cooking tables really do continue onto the next page, with the footnotes printed at the end.
- Manuals get revised. A new version that changes one temperature is a natural reason for a new release, and a stale
  graph fact is easy to explain.

Everything is made up: appliance names, model numbers, manuals and settings. No real brand or product is used, and
nothing here is cooking advice.

## How each pattern maps to the example

| Pattern | Example |
|---|---|
| Graph answers "which" | Which appliances can cook Chicken wings in Convection mode? |
| Passages answer "what does it say", with citations | What does the Home Oven 600 manual say about cleaning? |
| Conditional instruction needs context | A temperature needs the region, and the accessory when an appliance lists more than one |
| Footnote attached to a table row | F1: Preheat the oven for 10 minutes first |
| Table continues onto the next page | The Compact Oven 450 PDF cooking guide continues on page 2, where F1 is printed |
| Ambiguous name | "Chicken" is an alias of both Chicken wings and Whole chicken |
| Missing evidence | Whole chicken in Rotisserie mode is "still being tested" in the Air Fryer 300 manual |
| Rows that fail the contract | 400 °F (unit), a cited footnote with no text, an unknown mode "Dehydrate" |
| Catalog and document disagree | The catalog says "Air Fryer 300", the manual says "AirFryer 300" |
| Unsupported format | The Steam Oven 700 manual is a scanned PNG, reported and not extracted |
| Candidate, validate, switch, rollback | Manual MAN-600 version 3 changes 200 °C to 190 °C |

## Scope decisions

| Decision | Why |
|---|---|
| Neo4j 2026.10.2 Community in Docker, no APOC | The current release at build time. Nothing in the slice needs APOC; plain Cypher 25 covers writes, batched deletes and full-text search. |
| One database, every node carries `release_id` | Community edition has one user database. A property scope gives candidate isolation and rollback without Enterprise features. |
| Passages in a Neo4j full-text index by default, with file-backed alternatives | Keeps `./run.sh up` to one container while the passage store stays a separate artifact behind its own ports. `file-keyword` and `file-vector` show the two stores can be separate systems. |
| `UseInstruction` as the intermediary node | Temperature, unit, cook time, accessory, region and footnotes belong to one scoped instruction, not to appliance-to-food edges that could mix rows. |
| Rule-based table extraction, template composer, and hashing and word-overlap fallbacks for the local models | Deterministic, offline and free of keys. Each sits behind a port, so a model-backed implementation can replace it without changing the evidence checks; the embedder, re-ranker and name detector already have local-model versions (`./run.sh models`) that the fallbacks stand in for. |
| Required fields enforced in code | Existence and node key constraints are Enterprise-only. The contract validator and the graph integrity gate enforce them instead. |
| Two question forms only | Enough to show graph-first and documents-first routing. Anything else returns `unsupported_question` instead of a guess. |
| Region required for a temperature, accessory when an appliance lists more than one | Ask for the missing context, or show only the conditional manual entries. |
| Golden questions are a blocking gate | A candidate that changes the reviewed answers never serves. |
| Reset removes every release-scoped node | A renamed node label from an older schema can never leave stale facts in the dedicated POC database. |
| No Makefile | `run.sh` already is the single entry point and checks prerequisites; a Makefile would duplicate it. |

## Covered in this slice

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/ingest-pipeline-dark.svg">
    <img src="images/ingest-pipeline-light.svg" alt="Covered in this slice: discover, read pages, parse the table, merge pages, resolve names, validate, and build the graph and the passages. Not in this first slice: permissions, time validity, OCR and images, and hosted models; the document layer adds the middle two and permissions are not built." width="900">
  </picture>
</p>

- Discover and acquire (catalog, SHA-256, safe paths), read pages (Markdown and PDF text layer), parse the cooking
  guide table, consolidate fragments across pages, resolve names, validate against the contract, and build two
  outputs: graph facts and passages.
- Route, resolve, run a parameterized Cypher query, retrieve passages scoped by the graph result, check that each
  passage supports its assertion, and answer with evidence or say exactly what is missing.
- Build a candidate beside the live release, run six gates, switch the active pointer in one transaction, keep the
  previous release for rollback, and keep an append-only history.

## Not covered yet

- Permissions before retrieval in the appliance slice. The document corpus has them: every question reads only what its requester may read ([protection](protection.md)).
- Time validity (when a manual version applies) beyond recording `supersedes_version`.
- Withdrawal and correction of a source after publication, and propagation into answers.
- Answer caches.
- OCR, multimodal page models, images and charts. Scans are reported as unsupported.
- Object storage, managed knowledge bases and hosted models.
- Reading raw text as a fallback when a table cannot be parsed.
- Evaluation metrics beyond the golden questions.
- Indexing the separate documents a manual can refer readers to (accessory sheets, regional safety notices).

## Technical findings

1. **Full-text filters in Neo4j are post-filters.** The Cypher 25 `SEARCH` clause has no inner filter, so release and
   document-version scoping is applied after the top hits come back. With a large index a post-filter can silently
   drop relevant passages. A production setup needs per-release isolation or a store that filters first.
2. **The support check depends on row-aware chunking.** Checking that a passage states the food, mode, temperature,
   unit, accessory and footnote only works if a chunk keeps the header, the row and its footnote together. Generic
   fixed-size chunking can split them.
3. **Contract enforcement depends on the edition.** Property existence and node key constraints are Enterprise-only,
   so on Community the "required fields" part of the contract is enforced in code.
4. **API drift.** `db.index.fulltext.queryNodes` is deprecated in current Neo4j in favor of the `SEARCH` clause.
5. **Rollback depth.** "Keep the last good release" is one previous pointer, so rollback toggles between the last two
   releases. Switching to an older validated release is explicit (`release switch <id>`).
6. **Release isolation cost.** Without separate databases every query must filter by release, and old releases use
   space until discarded.
