# Understanding: PII redaction

Step 4 of 4 in [Understanding](../04-understanding.md), part 4 of 7 in the [document flow](../README.md). Previous: [Understanding: Chunking](03-chunking.md). Next: [Graph building: Ontology](../05-graph-building/01-ontology.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-understanding-pii-redaction-dark.svg">
    <img src="../../images/step-understanding-pii-redaction-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Understanding stage, step 4 of 4: PII redaction." width="760">
  </picture>
</p>

Emails, phone numbers, national ids, card numbers and IBANs are replaced by labels before any chunk or index is built. The source file is not changed, and nothing downstream ever holds the raw value.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/acme-supply-agreement-v2.md`: line 20 names a contract owner with an email and a phone number

The line in the contract:

<!-- output: s4-pii-in -->
```text
20:Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in
```

## Command

```bash
grep -n "contract owner" examples/flow/input/acme-supply-agreement-v2.md
./run.sh docs redact "The contract owner is Santosh Shinde (santosh.shinde@acme.example, +91 98765 43210)."
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain < examples/flow/queries/pii-chunk.cypher
```

## Output

The masking on its own, then the chunk as it is stored in Neo4j:

<!-- output: s4-pii-out -->
```text
The contract owner is Santosh Shinde ([email]@acme.example, [phone]).
masked: 1 email, 1 phone

chunk, text_as_stored
"ACME-SUPPLY@2:c004", "Either party may end this agreement with 90 days written notice. Notice is given to the contract owner named in Annex A. The contract owner is Santosh Shinde ([email]@acme.example, [phone])."
```

## In the graph

Not applicable: The masking changes the text of a chunk before it is written, so the graph never holds the original; it adds no node or relationship of its own.

## What to notice

- `[email]` and `[phone]` replace the values; the domain part `@acme.example` stays because only the address pattern is masked.
- The stored chunk is the masked text. A question about the owner's phone gets no number, by design.
- The name `Santosh Shinde` is not masked: the captures run with the offline fallbacks, which use the patterns only.

## Limits

- Offline, masking is pattern-based: it finds emails, phones and ids, not names. With `./run.sh models` a spaCy name model also masks names (English only, not exhaustive).
- The patterns are tuned for common formats; an unusual number format can slip through.

## Proof

- Code: `src/kg_poc/docint/privacy/redaction.py`
- Test: `tests/unit/test_docint_protect.py`

Back to the stage guide: [Understanding](../04-understanding.md). All steps: [the document flow](../README.md).
