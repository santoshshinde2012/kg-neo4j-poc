# Walkthrough: documents, from a folder to a cited answer

This page follows two real files through the whole document flow: a contract in Markdown and a vendor risk review as a PDF with a table, a chart and a scanned addendum page. It starts from an empty database and ends with answers on every rung of the answer ladder, including one the system declines. Each step has a diagram, the input, the command, the real output and a snapshot from Neo4j Browser where one helps.

The files are in `examples/flow/input`: [the contract](../examples/flow/input/acme-supply-agreement-v2.md), [the risk review PDF](../examples/flow/input/vendor-risk-review.pdf) and [the manifest](../examples/flow/input/manifest.json) that gives each file its id, version, valid dates and source access groups. Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files. For the same flow cut by stage, with every box of the stage map, see [the flow guides](flow/README.md). The commands are listed in the [CLI reference](cli.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/approach-dark.svg">
    <img src="images/approach-light.svg" alt="The approach in one picture: files go through a front door and readers, typed blocks, clean chunks, one Neo4j database for the knowledge base and the graph, retrieval and the answer ladder, with security, quality and operations across every step." width="900">
  </picture>
</p>

## The answer ladder

Every answer ends on one of four rungs, and a question that is unclear gets a question back. The rung comes from checks on the evidence, never from the writer.

| Rung | When | Seen in |
|---|---|---|
| ANSWER | every claim is supported by the cited text | step 5 |
| ANSWER WITH A WARNING | evidence is found, but the fit is thin or versions disagree | step 6 |
| PARTIAL ANSWER | part of the question is supported, the rest is named as not found | step 7 |
| COULD NOT ANSWER | nothing supports an answer; the system says why and shows related items, labeled as not an answer | step 8 |

## Step 1: Start Neo4j

Previous: [The answer ladder](#the-answer-ladder). Next: [Step 2: Ingest the files](#step-2-ingest-the-files).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-start-dark.svg">
    <img src="images/walk-start-light.svg" alt="Step diagram: Docker starts Neo4j and the schema is created, which leaves an empty database ready for documents." width="760">
  </picture>
</p>

Docker starts the database and the schema (constraints, the full-text index and the vector index) is created. Nothing is loaded yet.

**Input**

A machine with Docker. The settings come from `.env` (copy `.env.example`).

**Run**

```bash
./run.sh reset
./run.sh up
```

**Output**

The containers starting:

<!-- output: 00-up -->
```text
 Volume kg-neo4j-poc_neo4j-data Creating 
 Volume kg-neo4j-poc_neo4j-data Creating 
 Volume kg-neo4j-poc_neo4j-data Created 
 Volume kg-neo4j-poc_neo4j-data Created 
 Container kg-neo4j-poc-neo4j-1 Creating 
 Container kg-neo4j-poc-neo4j-1 Created 
 Container kg-neo4j-poc-neo4j-1 Starting 
 Container kg-neo4j-poc-neo4j-1 Started 
 Container kg-neo4j-poc-neo4j-1 Waiting 
 Container kg-neo4j-poc-neo4j-1 Healthy 
constraints and indexes are in place
Neo4j is up: bolt://localhost:17687  (browser: http://localhost:17474)
```

**In the graph.** Not applicable: the database is empty.

**Limits.** This is one local Neo4j Community instance. `./run.sh reset` deletes the data of this project in Docker, so back it up first if you want to keep it.

## Step 2: Ingest the files

Previous: [Step 1: Start Neo4j](#step-1-start-neo4j). Next: [Step 3: Build the graph](#step-3-build-the-graph).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-ingest-dark.svg">
    <img src="images/walk-ingest-light.svg" alt="Step diagram: A PDF and a Markdown file go through the front door and readers, are cut into chunks and stored in Neo4j." width="760">
  </picture>
</p>

The front door checks each file (type, size, password, malware scan) and records its hash. A reader turns it into typed blocks with page and box, sections are built from headings, and chunks are cut with a where-am-I line in front. Personal data is masked before anything is indexed: the contract's contact line holds an email and a phone number.

**Input**

The two files in `examples/flow/input` and their manifest.

**Run**

```bash
./run.sh docs ingest examples/flow/input
```

**Output**

What was read, what was masked and what was stored:

<!-- output: s4-ingest -->
```text
documents read: 2, sent to review: 0
  ACME-SUPPLY@2          markdown valid 2026-07-01 to now            5 sections, 6 chunks, 1 artifacts
  VENDOR-RISK-REVIEW@1   pdf   valid 2026-11-01 to now            4 sections, 7 chunks, 2 artifacts
  note: acme-supply-agreement-v2.md: masked 1 email, 1 phone before indexing (the source file is unchanged)
store: Document 2, Section 9, Chunk 13, Table 2, Figure 1, Form 0, NEXT 11
integrity: ok (4 rules)
```

**In the graph.** Drawn in [step 9](#step-9-look-at-it-in-neo4j): the documents, sections, chunks, tables and figure that this step stores (`view-lexical`).

**Limits.** Only the types in this sample are shown; every other type, with its reader and test, is in [document-types.md](document-types.md). OCR reads a scanned page only where an OCR engine is installed.

## Step 3: Build the graph

Previous: [Step 2: Ingest the files](#step-2-ingest-the-files). Next: [Step 4: Index the chunks](#step-4-index-the-chunks).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-graph-dark.svg">
    <img src="images/walk-graph-light.svg" alt="Step diagram: Entities and relations are found in the chunks, duplicates are merged, and communities are grouped." width="760">
  </picture>
</p>

Entities and relations are found in each chunk, checked against the ontology, and merged in layers: `ABC Limited` in the contract and `ABC Ltd` in the PDF become one organization. Communities group entities that link to each other.

**Input**

The chunks stored in step 2.

**Run**

```bash
./run.sh docs graph build
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/entities.cypher
```

**Output**

The build summary:

<!-- output: s5-build -->
```text
graph run graph-1c23a0568e (extractor rules, cache hits 0)
entities: Amount 1, Clause 5, Contract 1, Location 1, Obligation 1, Organization 4, Product 5
mentions 31, facts 12, SAME_AS 1, REFERS_TO 0, waiting for review 0
  same: ABC Limited = ABC Ltd (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:abc-limited>organization:abc-ltd]
left out by the checker: 0
  unresolved reference: ACME-SUPPLY@2: 'Annex A' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Policy 4.2' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Annex B' points at nothing in the corpus
integrity: ok (4 rules)
communities: 1 built, 6 entities grouped
```

The entities that remain after merging:

<!-- output: s5-entities-out -->
```text
type, name, mentions
"Amount", "USD 10,000", 1
"Clause", "Acme Supply Agreement: Approval and vendor list", 1
"Clause", "Acme Supply Agreement: Delivery", 1
"Clause", "Acme Supply Agreement: Notice period", 1
"Clause", "Acme Supply Agreement: Parties", 1
"Clause", "Acme Supply Agreement: Products and price", 2
"Contract", "Acme Supply Agreement", 6
"Location", "EU", 1
"Obligation", "90 days written notice", 1
"Organization", "ABC Ltd", 3
"Organization", "Acme Corp", 1
"Organization", "Globex", 2
"Organization", "Orion", 3
"Product", "Sensor-Y", 2
"Product", "Widget-X", 2
"Product", "bearings", 1
"Product", "seals", 1
"Product", "sensors", 1
```

**In the graph.** Drawn in [step 9](#step-9-look-at-it-in-neo4j): the facts between entities, the merged organization and the community (`view-entity-graph`, `view-resolution`, `view-communities`).

**Limits.** The extractor is rule-based by default: it finds organizations by a legal suffix, a name in the vocabulary or a "supplies" line, and misses a vendor outside all three. Communities on a corpus this small mostly follow the documents.

## Step 4: Index the chunks

Previous: [Step 3: Build the graph](#step-3-build-the-graph). Next: [Step 5: Ask: ANSWER](#step-5-ask-answer).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-index-dark.svg">
    <img src="images/walk-index-light.svg" alt="Step diagram: Every chunk is embedded and indexed by keyword, so a question can find it by words and by similarity." width="760">
  </picture>
</p>

Each chunk gets a vector (the model name is saved with it) and goes into the keyword index. Both live in Neo4j beside the graph.

**Input**

The chunks stored in step 2.

**Run**

```bash
./run.sh docs index
```

**Output**

The index summary:

<!-- output: s6-index -->
```text
embedded 13 chunks with hashing-256 (256 dimensions); 0 hidden chunks left out
```

**In the graph.** Not applicable: indexing adds search data to the chunks that step 2 stored and draws no new node or relationship.

**Limits.** The default embedder matches words, not meaning. A model embedder (`KG_EMBED_MODEL`) is optional and tested with a fake server only.

## Step 5: Ask: ANSWER

Previous: [Step 4: Index the chunks](#step-4-index-the-chunks). Next: [Step 6: Ask: ANSWER WITH A WARNING](#step-6-ask-answer-with-a-warning).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-answer-dark.svg">
    <img src="images/walk-answer-light.svg" alt="Step diagram: A question is routed, evidence is found, its claims are checked against the text and a cited answer returns." width="760">
  </picture>
</p>

A router picks a path, search and the graph gather evidence, a writer drafts claims, and a checker keeps only the claims the cited text supports. These four questions are answered from running text, from a table, from the scanned page that OCR read, and from a table row that the question names by an attribute (the router reads the table first).

**Input**

Four questions about the two documents, asked by a user in the groups the sample files are labeled for (`export KG_USER=analyst KG_GROUPS=procurement,legal,risk,finance`).

**Run**

```bash
./run.sh docs ask "Which vendor carries the highest risk?"
./run.sh docs ask "What is the unit price of Widget-X?"
./run.sh docs ask "How many days notice for renewal in the addendum?"
./run.sh docs ask "What is Orion's risk level?"
```

**Output**

From the PDF's text:

<!-- output: s7-ask-answer -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Orion carries the highest risk because it is a single source for sensors. [E1]

Sources:
  [E1] Vendor Risk Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.4, 0.6, 0.4))
```

From the contract's price table:

<!-- output: s7-ask-table -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (numbers in a table are read from the table itself)

Widget-X, Unit price (USD): 13.50 (table with columns Product, Unit price (USD), Minimum order) [E1]

Sources:
  [E1] Acme Supply Agreement 2, page 1 (valid from 2026-07-01)
```

From the scanned page (page 3):

<!-- output: s7-ask-scan -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Renewal notice must be given 90 days before expiry. [E1]

Sources:
  [E1] Vendor Risk Review 1, page 3, 3. Spend by region (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2))
```

From the risk table's Orion row:

<!-- output: s7-ask-orion -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (a value in a table is read from the table itself)

Orion, Risk: High (table with columns Vendor, Region, Spend, Risk) [E1]

Sources:
  [E1] Vendor Risk Review 1, page 1 (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

**In the graph.** Not applicable: asking only reads the graph and writes nothing.

**Limits.** The router, the writer and the checker are rule-based by default. A question phrased with words the page does not use can decline even when the page has the answer.

## Step 6: Ask: ANSWER WITH A WARNING

Previous: [Step 5: Ask: ANSWER](#step-5-ask-answer). Next: [Step 7: Ask: PARTIAL ANSWER](#step-7-ask-partial-answer).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-warning-dark.svg">
    <img src="images/walk-warning-light.svg" alt="Step diagram: Evidence is found but only part of the question's words appear in it, so the answer carries a warning." width="760">
  </picture>
</p>

The system found something near the question, but only some of the question's words appear in it (here it found the table's header line, not the vendors). It does not hide that: the answer carries a warning, and the source is shown so a person can judge. Treat a warning as a prompt to open the source, not as a result.

**Input**

A question whose words only partly match the page.

**Run**

```bash
./run.sh docs ask "Which vendors carry high risk?"
```

**Output**

The warning is printed under the claim:

<!-- output: s7-ask-warning -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER WITH A WARNING]  route: simple_fact (a single fact is found by search and re-rank)

Columns: Vendor, Region, Spend, Risk. [E3]
  ! the evidence is thin: only part of the question's words appear in it

Sources:
  [E3] Vendor Risk Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

**In the graph.** Not applicable: asking only reads the graph and writes nothing.

**Limits.** A warning means the evidence fits thinly or two versions disagree; it does not say which one is right. Choosing between versions is left to the person who reads it.

## Step 7: Ask: PARTIAL ANSWER

Previous: [Step 6: Ask: ANSWER WITH A WARNING](#step-6-ask-answer-with-a-warning). Next: [Step 8: Ask: a question the system declines](#step-8-ask-a-question-the-system-declines).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-partial-dark.svg">
    <img src="images/walk-partial-light.svg" alt="Step diagram: One part of the question is found and cited, the other part is named as not found." width="760">
  </picture>
</p>

The question has two parts. The price is in the contract's table, so it is answered and cited. The payment terms are in no document, so the answer names them as not found instead of guessing.

**Input**

A question with two parts, one of them not in the documents.

**Run**

```bash
./run.sh docs ask "What are the unit price of Widget-X and the payment terms?"
```

**Output**

One part answered, one part named as missing:

<!-- output: s7-ask-partial -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[PARTIAL ANSWER]  route: sheet (numbers in a table are read from the table itself)

Widget-X, Unit price (USD): 13.50 (table with columns Product, Unit price (USD), Minimum order) [E1]
  ! no evidence was found for: the payment terms

Sources:
  [E1] Acme Supply Agreement 2, page 1 (valid from 2026-07-01)
```

**In the graph.** Not applicable: asking only reads the graph and writes nothing.

**Limits.** The part that is not found is named, never filled in. The checks are rule-based by default, so a question phrased with words the page does not use can decline.

## Step 8: Ask: a question the system declines

Previous: [Step 7: Ask: PARTIAL ANSWER](#step-7-ask-partial-answer). Next: [Step 9: Look at it in Neo4j](#step-9-look-at-it-in-neo4j).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-decline-dark.svg">
    <img src="images/walk-decline-light.svg" alt="Step diagram: Nothing in the documents supports an answer, so the system declines, says why, and shows related items." width="760">
  </picture>
</p>

The contract says late delivery is reported to the buyer, and nothing states a penalty. The system declines, gives the reason, lists the nearest items under the label "Related, not an answer", and tells the person what to do next. It is logged as a gap for the weekly review.

**Input**

A question whose answer is not in the documents.

**Run**

```bash
./run.sh docs ask "What is the penalty for late delivery?"
./run.sh docs gaps
```

**Output**

The decline, with related items labeled as not an answer:

<!-- output: s7-ask-decline -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[COULD NOT ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

I could not find this. I looked in documents (rerank search).
  Why: the information is not in the documents

Related, not an answer:
  [E1] Acme Supply Agreement 2, page 2, 5. Delivery (valid from 2026-07-01): The Supplier delivers within 14 days of an order. Late delivery is reported to the Customer's buyer 
  [E2] Vendor Risk Review 1, page 3, 3. Spend by region (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2)): ADDENDUM 3 TO THE SUPPLY AGREEMENT

Renewal notice must be given 90 days before expiry. Late notice 

Ask with other words, name the document, or send the file that holds the answer.
```

The gap log entry it created:

<!-- output: s7-gaps -->
```text
Gap review for the last 7 days: 3 gap(s), 3 open

    2  not in the documents
    1  reported by a person

Asked more than once (add or fix a document):
  3x  what is the penalty for late delivery?

Items:
  G0001  [not in the documents]  What is the penalty for late delivery?
  G0002  [not in the documents]  What is the penalty for late delivery?
  G0003  [reported by a person]  What is the penalty for late delivery?
```

**In the graph.** Not applicable: asking only reads the graph and writes nothing.

**Limits.** The related items shown with a refusal are labeled as not an answer. Who may see which answer is decided by the source's access rules: a question reads only the documents its requester may read, and a hidden document reads like a missing one.

## Step 9: Look at it in Neo4j

Previous: [Step 8: Ask: a question the system declines](#step-8-ask-a-question-the-system-declines). Next: [Advantages, and where you saw each one](#advantages-and-where-you-saw-each-one).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/walk-neo4j-dark.svg">
    <img src="images/walk-neo4j-light.svg" alt="Step diagram: Neo4j Browser shows the lexical graph, the entity graph with its merged organization, and the communities." width="760">
  </picture>
</p>

The same data can be read with Cypher or in Neo4j Browser. The counts match the ingest and build summaries above.

**Input**

The queries in `examples/flow/queries`.

**Run**

```bash
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/counts.cypher
```

**Output**

Nodes by label:

<!-- output: s6-counts-out -->
```text
label, nodes
"Chunk", 13
"Community", 1
"Document", 2
"Entity", 19
"Figure", 1
"Mention", 31
"Section", 9
"Table", 2
```

The unified document model as stored: Document, Section, Chunk, Table and Figure (query `examples/flow/queries/view-lexical.cypher`):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/flow/flow-lexical-graph-dark.png">
    <img src="images/flow/flow-lexical-graph-light.png" alt="Neo4j Browser graph. Two blue document nodes, each joined to gray section nodes, which are joined to yellow chunk nodes, green table nodes and pink figure nodes." width="760">
  </picture>
</p>

Counted from the same query:

<!-- output: view-counts-lexical -->
```text
Nodes drawn: 27
  Chunk          13
  Section         9
  Document        2
  Table           2
  Figure          1
Relationships drawn: 25
  HAS_CHUNK      13
  HAS_SECTION     9
  HAS_TABLE       2
  HAS_FIGURE      1
```

The facts between entities (query `examples/flow/queries/view-entity-graph.cypher`):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/flow/flow-entity-graph-dark.png">
    <img src="images/flow/flow-entity-graph-light.png" alt="Neo4j Browser graph of purple entity nodes joined by arrows named after the relation, such as PARTY_TO, SUPPLIES and HAS_OBLIGATION." width="760">
  </picture>
</p>

Counted from the same query:

<!-- output: view-counts-entity-graph -->
```text
Nodes drawn: 15
  Entity           15
Relationships drawn: 13
  HAS_CLAUSE        6
  SUPPLIES          3
  PARTY_TO          2
  HAS_OBLIGATION    1
  SAME_AS           1
```

The mentions in both documents that resolve to the merged organization (query `examples/flow/queries/view-resolution.cypher`):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/flow/flow-resolution-dark.png">
    <img src="images/flow/flow-resolution-light.png" alt="Neo4j Browser graph. Gray mention nodes in two documents point with RESOLVES_TO to two purple entity nodes for ABC Ltd and ABC Limited, which are joined by SAME_AS." width="760">
  </picture>
</p>

Counted from the same query:

<!-- output: view-counts-resolution -->
```text
Nodes drawn: 13
  Chunk           3
  Mention         3
  Section         3
  Document        2
  Entity          2
Relationships drawn: 13
  HAS_CHUNK       3
  HAS_MENTION     3
  HAS_SECTION     3
  RESOLVES_TO     3
  SAME_AS         1
```

The community and its entities (query `examples/flow/queries/view-communities.cypher`):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/flow/flow-communities-dark.png">
    <img src="images/flow/flow-communities-light.png" alt="Neo4j Browser graph. Purple entity nodes point with IN_COMMUNITY to a red community node." width="760">
  </picture>
</p>

Counted from the same query:

<!-- output: view-counts-communities -->
```text
Nodes drawn: 7
  Entity          6
  Community       1
Relationships drawn: 6
  IN_COMMUNITY    6
```

The whole knowledge graph (query `examples/flow/queries/view-knowledge-graph.cypher`; the counts are in [the knowledge graph step](flow/06-knowledge-stores/01-knowledge-graph.md)):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/flow/flow-knowledge-graph-dark.png">
    <img src="images/flow/flow-knowledge-graph-light.png" alt="Neo4j Browser graph of everything stored. Blue document nodes, gray sections, yellow chunks, small gray mentions, purple entities and a red community node, joined by their relationships." width="760">
  </picture>
</p>

Counted from the same query:

<!-- output: view-counts-knowledge-graph -->
```text
Nodes drawn: 75
  Mention        31
  Entity         19
  Chunk          13
  Section         9
  Document        2
  Community       1
Relationships drawn: 99
  HAS_MENTION    31
  RESOLVES_TO    31
  HAS_CHUNK      13
  HAS_SECTION     9
  HAS_CLAUSE      6
  IN_COMMUNITY    6
  PARTY_TO        2
  SAME_AS         1
```

**Limits.** Neo4j Browser draws what a query returns, so a larger graph needs a limit or a filter in the query. The counts under a picture are of that picture, not of the whole database.

## Advantages, and where you saw each one

| Advantage | Where |
|---|---|
| Every claim carries a source with page, version and valid date | steps 5 to 8 |
| The system says what it does not know instead of inventing | steps 7 and 8 |
| One database for text, vectors and the graph, so one backup and one query language | steps 2 to 4, 9 |
| The same company in two spellings is one node, and a merge can be undone | step 3 |
| Personal data never reaches the indexes | step 2 |
| A question that needs a table is read from the table | step 5 |
| Every gap is logged with a reason for a weekly review | step 8 |

## Limits, stated plainly

- The router, the writer and the extractor are rule-based by default. A question phrased with words the page does not use can decline even when the page has the answer; that is the checker being strict, not a bug.
- Organizations are found by a legal suffix, by a name in `data/docint/vocabulary.json`, or by a "supplies" line. A vendor outside all three is missed.
- These captures use the offline fallbacks, so the embedder matches words, not meaning. `./run.sh models` adds a small local embedding model and a cross-encoder re-ranker; an Ollama embedder (`KG_EMBED_MODEL`) is tested with a fake server only.
- Communities on a corpus this small mostly follow the documents. Leiden (Neo4j Graph Data Science) is used.
- OCR reads the scanned page only where an OCR engine is installed. Handwriting and equations in PDF files are not read.
- This walkthrough asks as a user and groups the caller states (`KG_USER`, `KG_GROUPS`, the labeled stated mode); a Keycloak sign-in proves who is asking instead (`docs/sign-in.md`).

## Next steps

1. Replace the sample files with 50 to 200 real ones and run steps 2 to 4 again ([rollout](rollout.md), phase 0).
2. Write golden questions for your own files, with some that must decline (the sample set in `data/docint/gold/answers.json` has 43), and run `./run.sh docs ask-eval`.
3. Turn on a local model for extraction or answers (`KG_EXTRACT_MODEL`, `KG_ANSWER_MODEL`) and compare the answers with `./run.sh docs compare`.
4. Put the weekly review in a calendar: [operations](operations.md#running-the-document-corpus-week-by-week).
