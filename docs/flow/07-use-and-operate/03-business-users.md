# Use and operate: Business users

Step 3 of 4 in [Use and operate](../07-use-and-operate.md), part 7 of 7 in the [document flow](../README.md). Previous: [Use and operate: LLM answers with citations](02-llm-answers-with-citations.md). Next: [Use and operate: Monitoring and re-ingest](04-monitoring-and-reingest.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-use-and-operate-business-users-dark.svg">
    <img src="../../images/step-use-and-operate-business-users-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Use and operate stage, step 3 of 4: Business users." width="760">
  </picture>
</p>

A person gets the answer text, the rung, the sources with page and version, and one tap to say it was good or wrong. A thumbs-down or a report opens an entry in the gap log. This POC offers those taps as commands.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input`: the answer to `Which vendor carries the highest risk?`, and a decline

## Command

```bash
./run.sh docs ask "Which vendor carries the highest risk?" --json
./run.sh docs feedback ANSWER_ID up
./run.sh docs report ANSWER_ID "the contract should say"
```

## Output

The answer's fields as JSON, a thumbs-up, and a report on the decline:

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

## In the graph

Not applicable: Users and their roles are kept in a store outside the graph, and an answer is only read from it; nothing about users is written to Neo4j.

## What to notice

- The JSON carries what a screen would show: the text, the rung, the route and the evidence with page and chunk.
- `feedback` and `report` return an id; the report turned the decline into an entry in the gap log (next step).
- Signed in, four business users asking the same question get different answers, a removal applies on the next request and a rights change after `docs acl-refresh`: the sign-in walkthrough (`docs/sign-in-walkthrough.md`) shows it with real output.

## Limits

- There is no web screen: business users reach the system through the CLI or the HTTP API (`./run.sh api`, a Keycloak bearer token on every request). A screen would call the same service.

## Proof

- Code: `src/kg_poc/docint/ops/feedback.py`, `src/kg_poc/cli/ops.py`
- Test: `tests/unit/test_docint_operate.py`

Back to the stage guide: [Use and operate](../07-use-and-operate.md). All steps: [the document flow](../README.md).
