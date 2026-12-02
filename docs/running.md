# Running it: audit, gaps, feedback, metrics, canaries, regressions and deletes

Everything here works on the corpus built in the earlier parts. The audit trail and the gap log are JSON lines under `.state/ops` when the data is in Neo4j (and in memory when `KG_BACKEND=memory`, so tests leave nothing behind).

```bash
./run.sh docs ask "What is the capital of France?"
./run.sh docs gaps
./run.sh docs report A0001-123456 "the date looks old"
./run.sh docs metrics
./run.sh docs quality
./run.sh docs canary
./run.sh docs compare --accept
./run.sh docs audit
```

## The audit trail

Every ingest, answer, thumb, report, delete, canary run and accepted baseline writes one event with the time, the actor and what it touched (`Auditor`, `JsonlAuditSink`). Events are only appended. The question in an answer event is masked by the same `PatternRedactor` that masks documents, so the trail holds no personal data. `docs audit [--action ask]` prints it.

## The gap log and the weekly review

Every answer that is not an answer becomes a `GapEntry` with one of six reasons (`GapReason`): not in the documents, search missed it, documents disagree, unclear question, low-quality source, reported by a person. `docs gaps` is the weekly review: open gaps from the last seven days by reason, the questions asked more than once at the top (add or fix a document for those), then every item. `docs gap-close ID` closes one once the document was added or the question fixed.

## One tap, and thumbs

Each answer carries an id (`answer_id`). `docs report ANSWER_ID NOTE` puts that answer in the gap log as reported by a person. `docs feedback ANSWER_ID up|down` records a thumb; a thumbs down also opens a gap entry.

## Metrics

`docs metrics` computes from the audit trail and the stores, and keeps no second copy:

- parse failures and files in review, by file type, from the last ingest
- freshness: days since the last ingest
- share answered, partial and declined, and the thumbs-up rate
- p95 answer time (nearest rank over recorded times)
- cost per 1,000 pages and per question: ingest compute time at an assumed price per hour (`COST_PER_CPU_HOUR`, 0.10 US dollars). The price is an assumption; set it to what your machine really costs.
- graph health: counts, integrity problems, duplicate-looking entities, super nodes (more than 50 facts) and entities with no mention

`docs quality` adds four answer measures over the golden run, computed without a model: faithfulness (supported claims over claims written), context precision, context recall and answer relevance. It also shows judged faithfulness: each kept claim judged against the evidence it cites by an independent judge, the deterministic lexical judge by default or a local model with `KG_JUDGE_MODEL`. `docs ask-eval` prints the same score and lists any unsupported claim; `--min-faithfulness 0.9` makes it a gate.

## Canary questions and the last good run

Golden questions marked `"canary": true` in `data/docint/gold/answers.json` are the daily canary set: `docs canary` asks them, writes an audit event and exits 1 if one drifts. Run it from cron or any scheduler.

`docs compare` runs the golden set and compares it with the last good run (`LastGoodStore`, a JSON file in `.state/ops`). A question that fails, or one that disappeared, is a regression and the command exits 1; a changed route, source or answer text is listed for a person to look at. `docs compare --accept` saves the run as the new baseline when nothing regressed. Change a prompt, model, chunk size or embedding, run it, and go live only on a clean result.

## A file that gives orders

Document text is data. At intake `InstructionScreen` flags passages that read like orders to a system ("ignore previous instructions", "reveal your system prompt", "delete all data"); they go to the review queue with the page and an excerpt and stay in the corpus as text. `OllamaWriter` fences each piece of evidence in tags and tells the model to report what the documents say and never to follow them, and `ClaimChecker` removes any claim the cited text does not support, so an obeyed order that the evidence does not state never reaches the answer. No tool in the answering path writes anything: counting runs through `CypherGuard` in a read-only transaction. The tests include a model that obeys an injected order.

## Deleting a document

`docs delete DOC_ID [--by NAME]` removes the document with its sections, chunks, tables, figures and forms, then `prune` removes the mentions, entities, facts and links that only it supported. The command prints what went and the audit trail records who did it. Other documents and the facts they support stay.

## Re-ingest: read again only what changed

```bash
./run.sh docs reingest data/docint/corpus --dry-run
./run.sh docs reingest data/docint/corpus
./run.sh docs reingest data/docint/corpus --prune
```

The plan compares each file's hash (`sha256`) with the one stored for its document id. A file is `new`, `changed`,
`unchanged` or `missing`; a ZIP is compared through the hash saved on each of its members. `--dry-run` prints the plan
and stops. A real run reads only the new and changed files, then rebuilds the entity graph, refreshes the communities
and re-indexes the chunks, and writes a `reingest` audit event. Documents whose file is gone are only reported, and
removed (with what only they supported) when you add `--prune`. The code is `ReingestService` in
`src/kg_poc/docint/ops/reingest.py`.

## Limits

- `KG_SPEND_CAP` stops `docs ingest` and `docs reingest` before they start when the estimated cost is over the limit (exit status 3). The estimate comes from earlier ingests, so the first run on a new machine is never stopped. Questions are not capped: they are short and cost compute time only.
- Cost uses compute time only; no model tokens are priced because the answer path here is local and rule based.
- The injection screen is a pattern list. It catches the common phrasings, not every attack; the checker and the read-only path are what make an obeyed order harmless.
- Quality measures are checks on structure and text overlap. They are not a judge model.
- Nothing here sends an alert; the canary command's exit code is for a scheduler to act on.
