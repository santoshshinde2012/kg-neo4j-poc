# Glossary

The words this proof of concept uses, what each one means here, and where to find it in the code, the commands and
the guides. [Stage checklist](stage-checklist.md) lists every box of the seven stages with its code, command and test;
this page explains the words.

## The workflow

| Term | In this proof of concept | Where to look |
|---|---|---|
| Stage | One of the seven parts of the architecture, from business sources to use and operate | [Document flow](flow/README.md) |
| Box, step guide | One component inside a stage (OCR, chunking, entity resolution); each box has its own step guide | [Stage checklist](stage-checklist.md) |
| Journey stage | One of the thirteen stages the one-PDF page follows, from the input file to re-run, update and remove | [One PDF into a knowledge graph](one-pdf-journey.md) |
| Stage map | The picture of the seven stages, left to right | [README](../README.md) |
| Capture | A real run of a command whose output is saved and shown in a guide, so the guide cannot drift from the code | `scripts/capture_flow.sh`, `scripts/capture_one_pdf.sh` |
| Probe | A small command that runs one step on one file without a database | `scripts/flow_probe.py` |

## Sources and intake

| Term | In this proof of concept | Where to look |
|---|---|---|
| Business sources | A corpus entry for each file, with a `manifest.json` that gives id, version, valid dates and access groups | [Flow guide 1](flow/01-business-sources.md), `src/kg_poc/docint/corpus.py` |
| Front door | The intake step that runs before any reader: hash, true type, then every check | [Flow guide 2](flow/02-intake.md), `src/kg_poc/docint/frontdoor/door.py` |
| Detect type | Type detection from the first bytes, not the file name | `src/kg_poc/docint/frontdoor/types.py` |
| Malware scan | A scanner port with ClamAV, a local signature check and a stub | [Protection](protection.md), `src/kg_poc/docint/frontdoor/scanners.py` |
| Capture ACL | Source access rules stored as metadata on the document. Every question enforces them, deny by default | `src/kg_poc/docint/acl.py`, `src/kg_poc/docint/access.py` |
| Requester | Who is asking: a user and groups (`--user`, `--group`, or `KG_USER`, `KG_GROUPS`). A question reads only the documents whose rules name one of them or `public` | [Protection](protection.md), `src/kg_poc/docint/access.py` |
| Hold, review queue | A file that fails intake is held with a reason and shown to a person; the rest continues | [Troubleshooting](troubleshooting.md) |
| Archive | A ZIP file, expanded and read file by file | `src/kg_poc/docint/archive.py` |

## Extraction and understanding

| Term | In this proof of concept | Where to look |
|---|---|---|
| Text and layout | Block readers for each file type, and a PDF reader that keeps lines, fonts and positions | [Document types](document-types.md), `src/kg_poc/docint/readers/` |
| Tables, forms, equations | Typed blocks, and table, form and figure artifacts that keep their structure | [Flow guide 3](flow/03-content-extraction.md) |
| Images, charts, OCR | Picture reader, OCR engines (Apple Vision, Tesseract) and chart interpreters | `src/kg_poc/docint/ocr/`, `src/kg_poc/docint/charts/` |
| Vision model | An optional local Ollama vision model that reads charts (`KG_VISION_MODEL`) | [Configuration](configuration.md) |
| Unified document model | `Document`, `Section`, `Chunk` and artifact records, with neighbors and valid dates | `src/kg_poc/docint/model.py` |
| Chunking, "where am I" line | Chunks that start with a context line: document, version and section path | [Flow guide 4](flow/04-understanding.md), `src/kg_poc/docint/chunking.py` |
| PII redaction | Masking of mailboxes, phones, card numbers, IBANs and national ids before any index (`KG_PII`), and person names with the local models | [Protection](protection.md) |
| Prompt injection | A screen that flags text that gives orders to the model | `src/kg_poc/docint/safety/injection.py` |

## Graph

| Term | In this proof of concept | Where to look |
|---|---|---|
| Ontology | A small fixed set of classes and relations that an extraction must fit | [Entity graph](entity-graph.md), `src/kg_poc/docint/graph/ontology.py` |
| Entities and relations | Entities with mentions, and facts that carry their evidence chunk and a confidence | [Flow guide 5](flow/05-graph-building.md) |
| Entity resolution | Five layers (exact name, strong id, candidate pairs, a judge, a review queue) after any earlier decision of a person. Merges are `SAME_AS` links that can be undone | `src/kg_poc/docint/graph/resolution/` |
| Cross-reference | A `REFERS_TO` link from a chunk to the section or document it names | `src/kg_poc/docint/graph/refs.py` |
| Communities and reports | Leiden communities (Neo4j Graph Data Science), each with a short report; plain-Python Louvain is the offline fallback. Whole-collection questions read the reports | [Communities](communities.md) |
| Provenance | Every fact and mention points to a chunk, a document and a version | [Flow guide 6](flow/06-knowledge-stores.md) |

## Stores and search

| Term | In this proof of concept | Where to look |
|---|---|---|
| Knowledge graph, vector index, keyword index | One Neo4j database holds all three: nodes and relationships, the `chunk_vec` vector index and a full-text index | [Search](search.md) |
| Hybrid retrieval | Keyword and vector hits joined by reciprocal rank fusion, then re-ranked (a cross-encoder with the local models, word overlap without them) | `src/kg_poc/docint/search/retrievers.py` |
| Local models, offline fallbacks | A small embedding model, a cross-encoder re-ranker and a spaCy name model (`./run.sh models`, `KG_MODELS`); without them hashing, word overlap and patterns only | [Search](search.md), [Infrastructure](infrastructure.md#local-models) |
| Versions, valid dates | Each document version is a record with `valid_from` and `valid_to`; `--as-of` asks as of a day | [Search](search.md) |

## Answers and operations

| Term | In this proof of concept | Where to look |
|---|---|---|
| Router | A rule router with five paths: simple fact, linked, sheet, counting and big picture | [Answers](answers.md), `src/kg_poc/docint/qa/router.py` |
| Text-to-Cypher | A fixed planner and a guarded read-only runner with a time limit and a row cap, never free-form generation | `src/kg_poc/docint/qa/cypher.py` |
| Answer with citations | A claim is shown only with the evidence that supports it | [Flow guide 7](flow/07-use-and-operate.md) |
| Answer ladder | Four rungs: ANSWER, ANSWER WITH A WARNING, PARTIAL ANSWER, COULD NOT ANSWER | `src/kg_poc/docint/qa/policy.py` |
| Conflict, ambiguity | Two versions that disagree are both shown; equal hits from different documents lead to a short question back | `src/kg_poc/docint/qa/conflicts.py`, `src/kg_poc/docint/qa/ambiguity.py` |
| Business user feedback | A thumb on an answer, or one tap to report it; a thumbs down opens a gap entry | [Running it](running.md#one-tap-and-thumbs) |
| Gap log | The questions the system could not answer, with a reason, for a weekly review | `src/kg_poc/docint/ops/gaps.py` |
| Audit trail | One record for each ask, ingest, delete and decision, and an `access_denied` record with ids only for what a requester could not read | `src/kg_poc/docint/ops/audit.py` |
| Golden questions, red-team set | Questions with known answers (`data/docint/gold/answers.json`), and hostile cases that must never leak or obey (`data/docint/redteam/cases.json`) | [Answers](answers.md#golden-questions), [Protection](protection.md) |
| Spend cap | A limit in US dollars that stops `docs ingest` and `docs reingest` before they start (`KG_SPEND_CAP`, exit status 3) | [Infrastructure](infrastructure.md#where-the-money-goes) |
| Monitoring | Metrics, canary questions, quality scores and a comparison with the last good run | `src/kg_poc/docint/ops/metrics.py` |
| Re-ingest | Read only what is new or changed, remove what vanished, then rebuild the graph, indexes and reports | `src/kg_poc/docint/ops/reingest.py` |
| Sign-in, identity provider | Keycloak, run through Docker Compose, proves who is asking with a signed access token; the realm `kgpoc` holds the users and groups | [Sign-in](sign-in.md) |
| Access token, bearer token | A short-lived signed token from Keycloak that names the user and their groups; the API reads it from `Authorization: Bearer` | [Sign-in](sign-in.md#how-a-token-is-checked) |
| Device login | A login where the terminal shows a code and the user approves it in a browser; the program never sees the password | [Sign-in](sign-in.md#sign-in-from-the-command-line) |
| Requester basis | How a requester was established: `token` (a checked sign-in) or `stated` (a typed name, for offline and development use) | `src/kg_poc/auth/resolve.py` |
| Group path, principal map | A Keycloak group is named by its path (`/finance/ap`); it maps to the source group of the same name, or as a map file says, with no inheritance | `src/kg_poc/auth/principals.py` |
| Live membership | Reading a user's current groups from Keycloak on each request (`KG_MEMBERSHIP=live`), so a removal applies at once | `src/kg_poc/auth/membership.py` |
| ACL refresh | Reading the rights from the source again and updating the stored ones without re-reading the text | `src/kg_poc/docint/ops/acl_refresh.py` |
| PKCE | Proof Key for Code Exchange: the browser login of `auth login --browser`, which binds the returned code to a secret only this program holds | [Sign-in](sign-in.md) |
| Service account | The `kgpoc-sync` client: it signs in with its own secret and may only read users and their groups, for live membership | `deploy/keycloak/kgpoc-realm.json` |
| Unresolved rule, unmapped principal | A source `group:` rule that no sign-in group grants, or a group path the principal map does not name. Both are denied, never guessed, and reported at intake and refresh | `src/kg_poc/docint/ops/principals.py` |
| Rollout, phase gate | Phases with entry and exit gates, and a register of open decisions | [Rollout](rollout.md) |

## First slice (appliance manuals)

| Term | Meaning | Where to look |
|---|---|---|
| Release | A built, checked, versioned set of graph data and passages | [Walkthrough](walkthrough.md) |
| Gate | One of six checks a release candidate must pass before it goes live | `src/kg_poc/release/checks.py` |
| Activate, roll back | Switch the live release in one transaction; return to the previous one with one command | `src/kg_poc/release/switching.py` |
| Passage | A piece of manual text that supports a fact | `src/kg_poc/retrieval/` |
| Pin | A question is answered against one release, so an answer does not change mid-conversation | `src/kg_poc/answering/pinning.py` |
| Withheld | A fact was found but its passage does not support it, so it is not shown | [Answers](answers.md) |
