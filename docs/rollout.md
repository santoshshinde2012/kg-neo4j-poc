# Rollout: phases, gates and the decisions to make first

The proof of concept shows that the approach works on a small sample. Taking it to real documents is a rollout, and a rollout needs two things written down before it starts: how far each phase goes before the next one begins (the gates), and who decides the open questions (the register). Both are proposals for the owners to edit. Nothing here has been agreed with anyone, and no threshold below comes from a measurement on real company data.

These four rollout gates are different from the six release gates in `src/kg_poc/release/checks.py`. The release gates run on every candidate release in seconds. The rollout gates are human sign-offs that open the next phase.

## Phases and gates

| Phase | Goal | Gate to leave the phase |
|---|---|---|
| 0. Prepare | Name the pilot documents and the questions people really ask. Fill the decision register below. Build the golden question set with its owner. | Gate 0: the register has an owner and a date for every open decision, and the golden set holds at least 30 questions, including some that must be declined. |
| 1. Pilot | One document family, a few users, English only. Run `./run.sh docs ingest`, `docs graph build`, `docs index` on the real files. | Gate 1: answer quality. The golden set passes (`./run.sh docs ask-eval` exits 0), every parse failure is explained in the review list, and a subject expert has read 20 answers and agrees with at least 18. |
| 2. Harden | More document types, the graph and the community reports, deletion and re-ingest rules, the weekly gap review. | Gate 2: honesty and safety. Every question that should decline does decline, the injection and personal-data tests pass (`./run.sh docs quality`), a deleted document leaves no fact that only it supported, and `./run.sh docs canary` runs daily without a failure. |
| 3. Production, one business unit | Real users, signed in through the company's identity provider so that the requester the access layer checks is the real person, monitoring and backups running. | Gate 3: operations. A backup was restored in a drill, a rollback was rehearsed, the on-call person knows the runbook in `docs/operations.md`, the cost per 1,000 pages and per question (`./run.sh docs metrics`) is inside the budget, and the share declined and the thumbs-up rate are above the targets in decision 11. |
| 4. Scale | More units, more documents, more replicas. | Gate 4: sign-off. The decision owners accept the measured quality, cost and incident record from phase 3, and the list of what stays out of version 1 (decision 14) is reviewed. |

How each gate maps to a command, so nobody argues about what "passes" means:

| Gate | What is checked | Command or file |
|---|---|---|
| 0 | the golden set exists and has declines | `data/docint/gold/answers.json` |
| 1 | golden answers, parse failures, expert agreement | `./run.sh docs ask-eval`, `./run.sh docs show`, a reviewed sample of `./run.sh docs ask` output |
| 2 | declines, injection, personal data, deletion, canary | `./run.sh docs quality`, `./run.sh docs redact`, `./run.sh docs delete DOC_ID`, `./run.sh docs canary` |
| 3 | restore drill, rollback drill, cost, answer mix | `./run.sh backup`, `./run.sh restore FILE --yes`, `./run.sh release rollback`, `./run.sh docs metrics` |
| 4 | the sign-off meeting | the record of gates 1 to 3 and `docs/stage-checklist.md` |

## Decision register

Seventeen questions that stay open until the team decides. For each one the register says what this proof of concept assumes, so the team can see what changes when it decides differently. The owner column is empty on purpose: it is the first thing to fill.

| No. | Decision | Why it matters | What the POC assumes today | Owner |
|---|---|---|---|---|
| 1 | Neo4j edition and hosting | Community has one administrator and no clustering or read-only roles | Community in Docker on one machine | |
| 2 | May document text go to an outside model provider | Decides whether extraction, embedding, vision and answer writing can use a hosted model | No. Everything runs locally; a local Ollama model is optional (`KG_EXTRACT_MODEL`, `KG_ANSWER_MODEL`, `KG_VISION_MODEL`, `KG_EMBED_MODEL`) | |
| 3 | Pilot scope | Which document family, which team | Contracts, vendor lists and a policy in `data/docint/corpus` | |
| 4 | Where files and permissions live today | Intake must read the same source of truth that access control uses | Files in a folder; the source's rules are copied as metadata and enforced on every question | |
| 5 | Who owns the ontology | Every new kind of thing or link needs one decision-maker | `src/kg_poc/docint/graph/ontology.py`, edited in code review | |
| 6 | Who reviews the merge queue and the gap log each week | Without a named person both queues grow and quality drifts | `./run.sh docs graph review` and `./run.sh docs gaps` exist; nobody is assigned | |
| 7 | Golden question set owner | The set is the definition of "correct" | `data/docint/gold/answers.json`, kept by the repository owners | |
| 8 | How people ask: chat, API or both | Decides the front end and the feedback taps | Command line only | |
| 9 | Languages | Chunking, extraction rules and the embedder are English | English only in version 1 | |
| 10 | Personal data rules | What is masked, what is kept, for how long | Pattern masking before the indexes (`KG_PII`); audit trail keeps no values | |
| 11 | Success targets and sign-off | Gates 1 to 3 need numbers | None set; see the proposals in the gates above | |
| 12 | Budget and dates | Decides hosting, model use and team time | None set | |
| 13 | First users and numbers | Sizes the infrastructure and the pilot | Not set; one developer machine | |
| 14 | What stays out of version 1 | Protects the schedule | Other languages, write-back, live web data, sign-in | |
| 15 | Keeping and deleting rules | Retention per document type and the deletion process | `./run.sh docs delete DOC_ID` removes the document and the facts only it supported | |
| 16 | Who answers "ask an owner" | The answer screen needs a person to route to | Not built; the answer says what is missing | |
| 17 | What we can reuse | Existing search, file stores, identity, model gateway | Nothing assumed | |

## What a phase 0 week looks like

1. Pick the pilot family and copy 50 to 200 representative files into a folder with a `manifest.json` that carries version, dates and the source's access groups.
2. Run `./run.sh docs ingest FOLDER` and read the report: what was rejected and why, what went to review.
3. Write the first 30 questions with the people who ask them, and mark which ones have no answer in the files.
4. Fill the register with names and dates.
5. Hold the Gate 0 check.

## Limits of this page

- The phase names and gate thresholds are a proposal. The proposal is four gates and a phase 0 to 4 rollout; the numbers (30 questions, 18 of 20 answers, and so on) are starting points that decision 11 replaces.
- No rollout was run. The commands named here are the ones this repository has and tests.
- The access layer takes who is asking from a Keycloak sign-in (`./run.sh auth login`, or a bearer token on the HTTP API); a typed name is a labeled offline mode. Gate 3 requires `KG_AUTH=oidc` before real documents are loaded.
