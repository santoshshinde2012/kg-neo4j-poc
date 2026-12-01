# Intake: Capture ACL

Step 3 of 3 in [Intake](../02-intake.md), part 2 of 7 in the [document flow](../README.md). Previous: [Intake: Malware scan](02-malware-scan.md). Next: [Content extraction: Text and layout](../03-content-extraction/01-text-and-layout.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../images/step-intake-capture-acl-dark.svg">
    <img src="../../images/step-intake-capture-acl-light.svg" alt="Where the step sits in its stage: the boxes of the stage side by side, with this one lit. The Intake stage, step 3 of 3: Capture ACL." width="760">
  </picture>
</p>

A document carries its source's access rules from the first minute: what the manifest says, plus the owner and permission bits on disk. They are stored as metadata, and every question is checked against them.

Every output below was captured from a real run (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

## Input

- `examples/flow/input/manifest.json`: ids, versions, valid dates and the groups allowed to read each document

The manifest next to the files:

<!-- output: s2-acl-in -->
```text
{
  "documents": [
    {"file": "acme-supply-agreement-v2.md", "key": "ACME-SUPPLY", "title": "Acme Supply Agreement", "version": "2", "valid_from": "2026-07-01", "acl": ["group:procurement", "group:legal"]},
    {"file": "vendor-risk-review.pdf", "key": "VENDOR-RISK-REVIEW", "title": "Vendor Risk Review", "version": "1", "valid_from": "2026-11-01", "acl": ["group:risk", "group:procurement"]}
  ]
}
```

## Command

```bash
cat examples/flow/input/manifest.json
uv run python scripts/flow_probe.py acl examples/flow/input
```

## Output

The rules captured for each document:

<!-- output: s2-acl-out -->
```text
{"id": "ACME-SUPPLY@2", "access_rules": ["group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"]}
{"id": "VENDOR-RISK-REVIEW@1", "access_rules": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"]}
```

## In the graph

Not applicable: The access rules are only captured here; they are stored later as a property of the Document node, which the view of the unified document model shows.

## What to notice

- Each document has the group rules from the manifest and two file-system rules (the owner and the mode).
- The rules are stored on the document and shown by `docs show`; every question then reads only the documents its requester may read (`group:`, `user:` or `public`; the file-system rules grant nothing).

## Limits

- A document with no `group:`, `user:` or `public` rule is unlabeled and nobody can read it. This guide asks as a name and groups the caller states (the labeled stated mode); a Keycloak sign-in proves who is asking instead (`docs/sign-in.md`).

## Proof

- Code: `src/kg_poc/docint/acl.py`
- Test: `tests/unit/test_docint_protect.py`

Back to the stage guide: [Intake](../02-intake.md). All steps: [the document flow](../README.md).
