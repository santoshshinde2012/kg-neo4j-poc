# Use and operate

Part 7 of 7 in the [document flow](README.md). Previous: [Knowledge stores](06-knowledge-stores.md). Next: [one PDF into a knowledge graph](../one-pdf-journey.md), the same flow in thirteen stages. 

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow-use-and-operate-dark.svg">
    <img src="../images/flow-use-and-operate-light.svg" alt="Stage diagram: a question goes through hybrid retrieval, an LLM answer with citations, business users with feedback, and monitoring with re-ingest, ending as a cited answer." width="760">
  </picture>
</p>

The last stage is where people meet the system. A question is routed, evidence is gathered with search and
the graph, claims are written and checked against their evidence, and the answer comes back with a label for how far the
system may commit: answer, answer with a warning, partial answer, or could not answer. The same stage watches the system:
metrics, the gap log and re-ingest.

Every output below was captured from a real run on the sample (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

<!-- stage-facts:begin -->
- **In:** A question, or a file that changed.
- **Out:** A checked answer with its citations, or only what changed rebuilt.
- **Command:** `./run.sh docs ask "<question>"`
<!-- stage-facts:end -->

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Hybrid retrieval](07-use-and-operate/01-hybrid-retrieval.md) | Keyword and vector results are combined by reciprocal rank fusion, and the best are re-ranked. |
| 2 | [LLM answers with citations](07-use-and-operate/02-llm-answers-with-citations.md) | A router picks a path (simple fact, table, linked, whole collection), evidence is gathered, and claims are written and checked against their evidence. |
| 3 | [Business users](07-use-and-operate/03-business-users.md) | A person gets the answer text, the rung, the sources with page and version, and one tap to say it was good or wrong. |
| 4 | [Monitoring and re-ingest](07-use-and-operate/04-monitoring-and-reingest.md) | Metrics, the gap log and the audit trail show how the system is doing. |
<!-- steps:end -->

## Step 1: Hybrid retrieval

Keyword and vector results are combined by reciprocal rank fusion, and the best are re-ranked. Each result carries its where-am-I line and score.

**Input**

The question `notice period`, with the stores built in the previous stages.

**Reproduce**

```bash
./run.sh docs search "notice period" --mode hybrid --limit 3
```

**Output**

The top three chunks:

<!-- output: s7-hybrid-out -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
3 result(s) for 'notice period' (hybrid)
1. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 3. Notice period (page 1)>  score 0.0328
   found by: vector #1, keyword #1
   Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A.
2. VENDOR-RISK-REVIEW@1 p.3  <Vendor Risk Review > Vendor risk review > 3. Spend by region (page 3)>  score 0.0323
   found by: vector #2, keyword #2
   ADDENDUM 3 TO THE SUPPLY AGREEMENT  Renewal notice must be given 90 days before expiry. Late notice renews the contract 
3. ACME-SUPPLY@2 p.1  <Acme Supply Agreement > 1. Parties (page 1)>  score 0.0159
   found by: vector #3
   This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). It covers the supply of Widg
```

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-hybrid-dark.png">
    <img src="../images/flow/flow-hybrid-light.png" alt="Neo4j Browser graph. Yellow chunk nodes found by the keyword index and by the vector index, each on its gray section node and blue document node." width="700">
  </picture>
</p>

The best keyword hits with the five chunks nearest to the top one by vector, each on its section and document. Query `examples/flow/queries/view-hybrid.cypher`; counted from it:

<!-- output: view-counts-hybrid -->
```text
Nodes drawn: 12
  Chunk           5
  Section         5
  Document        2
Relationships drawn: 10
  HAS_CHUNK       5
  HAS_SECTION     5
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/search/service.py`, `src/kg_poc/docint/search/retrievers.py`
- Test: `tests/unit/test_docint_search.py`

## Step 2: LLM answers with citations

A router picks a path (simple fact, table, linked, whole collection), evidence is gathered, and claims are written and checked. Every claim cites its source chunk, and the answer carries one of four rungs. The default writer is extractive; an Ollama writer can be set with `KG_ANSWER_MODEL`. The eight answers below cover each rung.

**Input**

Eight questions about the thread's two documents.

**Reproduce**

```bash
./run.sh docs ask "Which vendor carries the highest risk?"
./run.sh docs ask "What is the unit price of Widget-X?"
./run.sh docs ask "How many days notice for renewal in the addendum?"
./run.sh docs ask "What is Orion's risk level?"
./run.sh docs ask "Which vendors carry high risk?"
./run.sh docs ask "What are the unit price of Widget-X and the payment terms?"
./run.sh docs ask "What is the penalty for late delivery?"
./run.sh docs ask "Summarize the main themes across all documents"
```

**Output**

ANSWER, from the PDF's text (page 1):

<!-- output: s7-ask-answer -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Orion carries the highest risk because it is a single source for sensors. [E1]

Sources:
  [E1] Vendor Risk Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.4, 0.6, 0.4))
```

ANSWER, from the contract's price table:

<!-- output: s7-ask-table -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (numbers in a table are read from the table itself)

Widget-X, Unit price (USD): 13.50 (table with columns Product, Unit price (USD), Minimum order) [E1]

Sources:
  [E1] Acme Supply Agreement 2, page 1 (valid from 2026-07-01)
```

ANSWER, from the scanned page that OCR read (page 3):

<!-- output: s7-ask-scan -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Renewal notice must be given 90 days before expiry. [E1]

Sources:
  [E1] Vendor Risk Review 1, page 3, 3. Spend by region (valid from 2026-11-01, box (0.1, 0.1, 0.7, 0.2))
```

ANSWER, read from the risk table's Orion row (the router sends an attribute question to the table first):

<!-- output: s7-ask-orion -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: sheet (a value in a table is read from the table itself)

Orion, Risk: High (table with columns Vendor, Region, Spend, Risk) [E1]

Sources:
  [E1] Vendor Risk Review 1, page 1 (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

ANSWER WITH A WARNING: the table row is found, but only part of the question's words appear in it:

<!-- output: s7-ask-warning -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER WITH A WARNING]  route: simple_fact (a single fact is found by search and re-rank)

Columns: Vendor, Region, Spend, Risk. [E3]
  ! the evidence is thin: only part of the question's words appear in it

Sources:
  [E3] Vendor Risk Review 1, page 1, 2. Spend by vendor (valid from 2026-11-01, box (0.1, 0.3, 0.8, 0.3))
```

PARTIAL ANSWER: the price is found, the payment terms are not in the documents:

<!-- output: s7-ask-partial -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[PARTIAL ANSWER]  route: sheet (numbers in a table are read from the table itself)

Widget-X, Unit price (USD): 13.50 (table with columns Product, Unit price (USD), Minimum order) [E1]
  ! no evidence was found for: the payment terms

Sources:
  [E1] Acme Supply Agreement 2, page 1 (valid from 2026-07-01)
```

COULD NOT ANSWER: the contract does not state a penalty, so the system says so and shows what it found nearby:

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

The whole-collection path, answered from the community report:

<!-- output: s7-ask-whole -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[ANSWER]  route: big_picture (a question about the whole collection, answered from community summaries)

Acme Supply Agreement / Acme Corp: 6 linked entities across 1 document(s) (Acme Supply Agreement). Main entities: Acme Supply Agreement (Contract), Acme Corp (Organization). Links: 5 HAS_CLAUSE, 1 PARTY_TO. Evidence: This agreement is made between Acme Corp ("the Customer") and ABC Limited ("the Supplier"). Evidence: The Supplier delivers the products below at these unit prices. [E1]

Sources:
  [E1] query result
```

> The default writer and router are rule-based. A question phrased with words the page does not use can decline even when the page has the answer: that is the checker being strict, not a bug.

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-citation-dark.png">
    <img src="../images/flow/flow-citation-light.png" alt="Neo4j Browser graph. A blue document node leads to the gray section node Spend by vendor, which leads to a yellow chunk node and a green table node." width="700">
  </picture>
</p>

The place an answer cites: the document version, the section Spend by vendor, and the chunk and table in it. Query `examples/flow/queries/view-citation.cypher`; counted from it:

<!-- output: view-counts-citation -->
```text
Nodes drawn: 5
  Chunk           2
  Document        1
  Section         1
  Table           1
Relationships drawn: 4
  HAS_CHUNK       2
  HAS_SECTION     1
  HAS_TABLE       1
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/qa/service.py`, `src/kg_poc/docint/qa/policy.py`
- Test: `tests/unit/test_docint_qa.py`

## Step 3: Business users

A person gets the answer text, the rung, the sources with page and version, and one tap to say it was good or wrong. A thumbs-down or a report opens an entry in the gap log. This POC offers those taps as commands; there is no web screen.

**Input**

The answer to "Which vendor carries the highest risk?" as JSON, and a decline:

**Reproduce**

```bash
./run.sh docs ask "Which vendor carries the highest risk?" --json
./run.sh docs feedback ANSWER_ID up
./run.sh docs report ANSWER_ID "the contract should say"
```

**Output**

The answer's fields, a thumbs-up, and a report on the decline:

<!-- output: s7-users-out -->
```text
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
{
  "answer_id": "A0001-525000",
  "question": "Which vendor carries the highest risk?",
  "rung": "answer",
  "text": "Orion carries the highest risk because it is a single source for sensors. [E1]",
  "route": {
    "path": "simple_fact",
    "reason": "a single fact is found by search and re-rank"
  },
  "warnings": [],
  "elapsed_ms": 94.75,
  "evidence": [
    {
      "id": "E1",
      "doc_id": "VENDOR-RISK-REVIEW@1",
      "page": 1,
      "section": "2. Spend by vendor",
      "chunk_id": "VENDOR-RISK-REVIEW@1:c004"
    }
  ]
}

$ ./run.sh docs feedback A0001-525000 up
recorded a thumbs up for A0001-525000
note: asking as 'analyst' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
$ ./run.sh docs report A0001-787000 "the contract should say"
thank you: G0003 is in the gap log (reported by a person)
```

> Command line only. A web screen would call the same service.

<!-- graph:begin -->
**In the graph**

Not applicable: Users and their roles are kept in a store outside the graph, and an answer is only read from it; nothing about users is written to Neo4j.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/ops/feedback.py`, `src/kg_poc/cli/ops.py`
- Test: `tests/unit/test_docint_operate.py`

## Step 4: Monitoring and re-ingest

Metrics, the gap log and the audit trail show how the system is doing; re-ingest compares a folder with what is stored by file hash and reads again only what changed, then rebuilds the graph, communities and indexes.

**Input**

The questions asked in this guide, and a changed copy of the contract (the notice period edited from 90 to 60 days).

**Reproduce**

```bash
./run.sh docs metrics
./run.sh docs gaps
./run.sh docs reingest examples/flow/input --dry-run
./run.sh docs reingest CHANGED_COPY --dry-run
```

**Output**

Metrics:

<!-- output: s7-metrics -->
```text
Operations metrics

  documents stored        2
  parse failures          0 of 2 files read
    by file type          none
  files in review         0 (from the last ingest)
  freshness               0.0 days since the last ingest
  questions               10
    answered              7 (70%)
    partial               1 (10%)
    declined              2 (20%)
  thumbs-up rate          100%
  p95 answer time         341.9 ms
  cost per 1,000 pages    $0.026233 (compute time at an assumed $0.10 per hour)
  cost per question       $0.00001312 (ingest compute spread over the questions asked)
  graph health            Entity 19, Canonical 18, Mention 31, SAME_AS 1, Fact 12, REFERS_TO 0, Review 0
    duplicate-looking     0
    super nodes           0 (more than 50 facts)
    no evidence           0 entities with no mention
```

The gap log for the week:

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

Re-ingest on the unchanged folder:

<!-- output: s7-reingest-same -->
```text
would read 0 file(s): 0 new, 0 changed; 2 unchanged
```

Re-ingest on a copy with one edit:

<!-- output: s7-reingest-changed -->
```text
$ diff examples/flow/input/acme-supply-agreement-v2.md <copy with one edit>
20c20
< Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in
---
> Either party may end this agreement with 60 days written notice. Notice is given to the contract owner named in

$ ./run.sh docs reingest <copy> --dry-run
would read 1 file(s): 0 new, 1 changed; 1 unchanged
  changed  acme-supply-agreement-v2.md  (ACME-SUPPLY@2)
```

> Both re-ingest runs are dry runs, so the guide leaves the data as it was. Drop `--dry-run` to apply.

<!-- graph:begin -->
**In the graph**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow/flow-monitoring-dark.png">
    <img src="../images/flow/flow-monitoring-light.png" alt="Neo4j Browser graph. Blue document nodes, one for each loaded document version, and light blue graph run nodes." width="700">
  </picture>
</p>

The records that monitoring and re-ingest read: one document node for each version loaded, and the build runs. Query `examples/flow/queries/view-monitoring.cypher`; counted from it:

<!-- output: view-counts-monitoring -->
```text
Nodes drawn: 3
  Document        2
  GraphRun        1
Relationships drawn: 0
```
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/ops/metrics.py`, `src/kg_poc/docint/ops/reingest.py`, `src/kg_poc/docint/ops/gaps.py`
- Test: `tests/unit/test_docint_stages.py`

<!-- stage-graph:begin -->
## In the graph

| Step | Picture | Nodes drawn | Relationships drawn |
|---|---|---|---|
| 1. Hybrid retrieval | `flow-hybrid` | 12 | 10 |
| 2. LLM answers with citations | `flow-citation` | 5 | 4 |
| 3. Business users | not applicable, see the step | - | - |
| 4. Monitoring and re-ingest | `flow-monitoring` | 3 | 0 |
<!-- stage-graph:end -->

## Advantages

- The answer says how far it may be trusted, and the decline is as visible as the answer.
- Every claim cites a chunk with its page and version; a reader can open the page.
- Gaps, feedback and re-ingest close the loop: what the system could not answer becomes a to-do list.

## Limits

- Router and writer are rule-based by default; a language model would handle more phrasings, and is tested with fake posts only.
- These captures use the word-overlap re-ranker, the offline fallback; after `./run.sh models` a cross-encoder re-ranks instead.
- No web screen: business users reach it through the CLI here.
- Re-ingest is manual or scheduled by you; there is no file watcher.

## Next steps

Back to the [flow index](README.md), on to [one PDF into a knowledge graph](../one-pdf-journey.md), or run the whole thing with `scripts/capture_flow.sh`.
