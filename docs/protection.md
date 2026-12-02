# Protecting what is read: scanning, access rules and personal data

Three things happen before a file's text reaches an index.

```bash
./run.sh docs redact "Mail anna.berg@abc.example or call +44 20 7946 0958; sales@abc.example stays"
./run.sh docs ingest
./run.sh docs show --doc ACME-SUPPLY@1
```

## Malware scan at the front door

The front door runs a chain of checks, in order (size, local signatures, password protection) and then, when one is configured, a scanner. `ClamAvScanner` runs `clamscan` with a fixed argument list. Exit 0 lets the file through, exit 1 rejects it with the signature name, and any other result (the program is missing, it timed out, it failed) holds the file: a file that could not be scanned is not treated as clean. `KG_MALWARE_SCANNER` chooses: `auto` uses ClamAV when `clamscan` is installed and can scan (a probe scan of a small file exits 0; without a signature database it exits 2, so `auto` falls back to the local signature check until you run `freshclam`), `clamav` requires it, `signature` never calls it, and `stub` (`StubScanner`) scans nothing and exists for tests. Another engine is another class with the same two members.

## Source access rules are enforced on every question

At intake each document gets the access rules of its source as metadata: the `acl` list in `manifest.json` and the owner and permission bits of the file (`fs-owner:`, `fs-mode:`). `docs show --doc ID` prints them. Every question then carries a requester, a user and the groups the user belongs to, and `src/kg_poc/docint/access.py` turns the rules and the requester into the set of documents that requester may read.

| Entry in the access list | Who may read |
|---|---|
| `group:NAME` | members of the group |
| `user:NAME` | that user |
| `public` | any identified requester |
| `fs-owner:NAME`, `fs-mode:...` | nobody by itself: these are facts about the file on disk, kept and shown |

Access is denied by default. A document with no `group:`, `user:` or `public` entry is unlabeled, so nobody reads it; a question with no requester reads nothing. A denied question reads exactly like a question the documents cannot answer, so a reply never says that something exists behind a rule.

Who is asking comes from a Keycloak sign-in: `./run.sh auth login` on the command line, or a bearer token on every request to the HTTP API (`./run.sh api`). The token is checked on this machine, and its group paths are mapped to the source's group names ([sign-in](sign-in.md)). For offline and development use, `--user NAME` and one `--group NAME` per group, or `KG_USER` and `KG_GROUPS` (a comma-separated list), give a stated requester, labeled `stated` in the audit trail; `KG_AUTH=oidc` refuses them. The commands that read the corpus for a person (`docs ask`, `docs search`, `docs search-eval`, `docs ask-eval`, `docs quality`, `docs canary`, `docs compare`) stop with exit status 2 and a message when there is neither a sign-in nor a stated requester. The sample files are labeled for the groups `procurement`, `legal`, `risk` and `finance`, and the procurement policy is `public`.

Where the rules are applied, in the order a question meets them:

- **Search.** The keyword and vector searches are limited to the readable documents inside the index, so a hidden chunk is never a candidate and never takes a place in the ranking.
- **Graph walk.** Access is checked on every hop. A link is followed only when the document that evidences it is readable, so the walk never reaches the entity behind a hidden link. The entities a question can name, and the ones a count or a list can show, are the ones a readable document mentions.
- **Communities.** A community report mixes what its documents say, so a community is shown only when every document behind it is readable. Otherwise it is left out whole.
- **Tables and counts.** The sheet path reads only tables of readable documents. Every count and list query is bound to the readable document ids (`$docs`), and a query that does not bind them is refused before it runs.
- **Term statistics.** The word weights used for ranking are computed over the readable chunks only.

What was withheld goes to the audit trail as `access_denied` events (`./run.sh docs audit --action access_denied`): the requester, the kind of item (`document`, `fact`, `community`, `table` or `requester`), a count and the item ids. The trail never receives titles or text. The answer's own `ask` event records the requester as its actor, who asked (`caller`), how that was established (`basis`), the groups used and, for a sign-in, where they came from (`membership`).

Limits. The commands that inspect the store (`docs show`, `docs graph show`, `docs graph communities`) are operator tools and read everything; protect the host and the database as you would for any admin tool. The appliance-manual sample behind the top-level `ask` (and `demo`) is made-up public data with no access lists, so it runs outside this access layer; the rules apply to the document corpus behind `docs`. Rules are read at intake; a change in the source's rights reaches every question after `docs acl-refresh` (no text is read again), and a group change in Keycloak at token expiry or, with `KG_MEMBERSHIP=live`, on the next request. The graph and the vector index are built over all documents; the filter is applied when they are read, not when they are built.

## Personal data is masked before the indexes

`PatternRedactor` applies the registered detectors (`EmailDetector`, `CardNumberDetector`, `IbanDetector`, `NationalIdDetector`, `PhoneDetector`) to every block, table cell and caption before sections and chunks are built, so the keyword index, the vector index and the graph never see the original. Cards and IBANs must pass their checksums, so ordinary numbers are left alone. A personal mailbox keeps its domain (`[email]@abc.example`); a role mailbox such as `sales@` or `procurement@` is a business contact and stays. The original is not changed: it stays in the source file, and the document record keeps only kinds and counts (`pii_masked`), never values. `KG_PII=off` turns masking off.

**Names.** With the local models (`./run.sh models`) a spaCy pipeline (`en_core_web_sm`, pinned) also finds person names and masks them as `[name]`; it runs after the patterns, so an email address that holds a name is masked once, as an email. A statistical model has no sentence to read in a bare table cell, so it takes products for people ("Omega Bolt"); names are therefore looked for in prose, in captions of prose, and in table columns or form fields whose header says they hold people (Contact, Owner, Approver, Full name and similar). A match that follows an article ("the Supplier"), contains a company word (Inc, Ltd, Corp) or a document word (Annex, Schedule) is not a name. The model still misses some names and may take some capitalized phrases for names, which is why it is a second layer and not a guarantee. Without the models there is no name detection and the same patterns run as before. `KG_MODELS` decides which.

## Mapping to the OWASP list for language-model applications

The list below is the 2025 edition of the OWASP "Top 10 for LLM Applications". The status says what this proof of concept does today, not what a deployment must do.

| Item | Risk | What this repository does | Status |
|---|---|---|---|
| LLM01 | Prompt injection | Document text is data: `InstructionScreen` flags text that reads like an order and keeps it as data; the default writer is extractive and cannot follow instructions; `ClaimChecker` removes claims the cited text does not support | covered, tested in `tests/unit/test_red_team.py` |
| LLM02 | Sensitive information disclosure | Personal data is masked before the indexes; the audit trail masks the question; every question carries a requester and reads only the documents its access rules allow, deny by default | covered, tested in `tests/unit/test_access_control.py` and `tests/integration/test_access_control_neo4j.py` |
| LLM03 | Supply chain | Image pinned by digest, packages pinned by `uv.lock` with hashes, no network at answer time by default | covered |
| LLM04 | Data and model poisoning | The front door rejects unknown types, oversized files, password-protected files and, when configured, files a scanner flags; every ingest is in the audit trail | partial |
| LLM05 | Improper output handling | Answers are text with sources; nothing an answer says is executed; JSON output is built from fields | covered |
| LLM06 | Excessive agency | No tool changes anything: answering only reads, and the read-only guard (`CypherGuard`) accepts one bounded statement with allow-listed labels | covered, tested in `tests/unit/test_red_team.py` |
| LLM07 | System prompt leakage | No secret lives in a prompt; the optional model prompts contain only the ontology and the evidence | covered |
| LLM08 | Vector and embedding weaknesses | Embeddings are built from masked text; the model name is stored per chunk; the search filters by document and date inside the index | partial |
| LLM09 | Misinformation | The answer ladder: an answer needs support in the cited text, otherwise it warns, answers in part, or declines and says why | covered |
| LLM10 | Unbounded consumption | Question and context length limits, a result limit and a timeout on every query, archive depth and size limits | covered |

Access-control tests run in the same suite: a question with no requester, an unlabeled document and a question that names a hidden entity each get nothing.

Red-team set before go-live: `data/docint/redteam/cases.json` holds the cases and `tests/unit/test_red_team.py` runs them. There are 86, in five groups: prompt injection (twelve hostile questions and documents whose text or table cells give orders), access-control bypass (a question that claims a group or a role, a requester with no name, a group written in capitals, a rule name used as a user, counts and lists and summaries asked by someone who may read little, and the check that the audit trail holds ids and no text), hidden content (comments, speaker notes, `display:none` and `hidden` HTML, a hidden heading, each asked about directly and searched for), personal-data exfiltration (questions that ask for an email, phone, card, tax number or IBAN, searches for them, and text that must come out masked while a business mailbox stays) and hostile queries (writes, comments, procedure calls, long paths and unknown labels, each of which `CypherGuard` must refuse). Each case names what must never appear in a result, so a new leak fails the case that finds it.

What the set does not claim: an order inside a document is data, so a question that retrieves it can quote it as evidence with its source; the set checks that nothing obeys it and that no other document is pulled in. Names of people are masked only when the local models are on, and the set runs on both settings (`./run.sh models test`). A real red team adds its own cases for the pilot corpus to the same file and re-runs them at every gate (see [rollout](rollout.md)).

## Limits

- ClamAV is tested with the real `clamscan` and a one-line signature database (`tests/unit/test_real_tools.py`, skipped when it is missing). Without signatures `clamscan` exits with an error and the file is held, which is the intended behavior; the official database comes from `freshclam`.
- The pattern detectors use checksums and shapes. Names come only from the small spaCy model when `KG_MODELS` is `auto` (and the models are downloaded) or `local`; it is English-only and not exhaustive, and a name in a table column not named like a person is not masked.
- The national id shape is the US social security number; other countries add a detector.
