# Protecting what is read: scanning, access rules and personal data

Three things happen before a file's text reaches an index.

```bash
./run.sh docs redact "Mail anna.berg@abc.example or call +44 20 7946 0958; sales@abc.example stays"
./run.sh docs ingest
./run.sh docs show --doc ACME-SUPPLY@1
```

## Malware scan at the front door

The front door runs a chain of checks, in order (size, local signatures, password protection) and then, when one is configured, a scanner. `ClamAvScanner` runs `clamscan` with a fixed argument list. Exit 0 lets the file through, exit 1 rejects it with the signature name, and any other result (the program is missing, it timed out, it failed) holds the file: a file that could not be scanned is not treated as clean. `KG_MALWARE_SCANNER` chooses: `auto` uses ClamAV when `clamscan` is installed and can scan (a probe scan of a small file exits 0; without a signature database it exits 2, so `auto` falls back to the local signature check until you run `freshclam`), `clamav` requires it, `signature` never calls it, and `stub` (`StubScanner`) scans nothing and exists for tests. Another engine is another class with the same two members.

## Source access rules are captured, not enforced

At intake each document gets the access rules of its source as metadata: the `acl` list in `manifest.json` (for example `["group:procurement"]`) and the owner and permission bits of the file (`fs-owner:`, `fs-mode:`). `docs show --doc ID` prints them. Nothing in this proof of concept decides who may see an answer; access control is out of scope and not built here, and a future access layer can read these values.

## Personal data is masked before the indexes

`PatternRedactor` applies the registered detectors (`EmailDetector`, `CardNumberDetector`, `IbanDetector`, `NationalIdDetector`, `PhoneDetector`) to every block, table cell and caption before sections and chunks are built, so the keyword index, the vector index and the graph never see the original. Cards and IBANs must pass their checksums, so ordinary numbers are left alone. A personal mailbox keeps its domain (`[email]@abc.example`); a role mailbox such as `sales@` or `procurement@` is a business contact and stays. The original is not changed: it stays in the source file, and the document record keeps only kinds and counts (`pii_masked`), never values. `KG_PII=off` turns masking off.

## Mapping to the OWASP list for language-model applications

The list below is the 2025 edition of the OWASP "Top 10 for LLM Applications". The status says what this proof of concept does today, not what a deployment must do.

| Item | Risk | What this repository does | Status |
|---|---|---|---|
| LLM01 | Prompt injection | Document text is data: `InstructionScreen` flags text that reads like an order and keeps it as data; the default writer is extractive and cannot follow instructions; `ClaimChecker` removes claims the cited text does not support | covered, tested in `tests/unit/test_red_team.py` |
| LLM02 | Sensitive information disclosure | Personal data is masked before the indexes; the audit trail masks the question; who may see which answer is the separate access-control work | partial |
| LLM03 | Supply chain | Image pinned by digest, packages pinned by `uv.lock` with hashes, no network at answer time by default | covered |
| LLM04 | Data and model poisoning | The front door rejects unknown types, oversized files, password-protected files and, when configured, files a scanner flags; every ingest is in the audit trail | partial |
| LLM05 | Improper output handling | Answers are text with sources; nothing an answer says is executed; JSON output is built from fields | covered |
| LLM06 | Excessive agency | No tool changes anything: answering only reads, and the read-only guard (`CypherGuard`) accepts one bounded statement with allow-listed labels | covered, tested in `tests/unit/test_red_team.py` |
| LLM07 | System prompt leakage | No secret lives in a prompt; the optional model prompts contain only the ontology and the evidence | covered |
| LLM08 | Vector and embedding weaknesses | Embeddings are built from masked text; the model name is stored per chunk; the search filters by document and date inside the index | partial |
| LLM09 | Misinformation | The answer ladder: an answer needs support in the cited text, otherwise it warns, answers in part, or declines and says why | covered |
| LLM10 | Unbounded consumption | Question and context length limits, a result limit and a timeout on every query, archive depth and size limits | covered |

Red-team test before go-live: `tests/unit/test_red_team.py` runs a document that gives orders, a question that gives orders and five hostile queries. It is a starting set. A real red team adds its own cases for the pilot corpus and re-runs them at every gate (see [rollout](rollout.md)).

## Limits

- ClamAV is tested with the real `clamscan` and a one-line signature database (`tests/unit/test_real_tools.py`, skipped when it is missing). Without signatures `clamscan` exits with an error and the file is held, which is the intended behavior; the official database comes from `freshclam`.
- Detectors are patterns with checksums. They do not find names in free text; a model-based detector would be another `PiiDetector`.
- The national id shape is the US social security number; other countries add a detector.
