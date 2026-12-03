# Intake

Part 2 of 7 in the [document flow](README.md). Previous: [Business sources](01-business-sources.md). Next: [Content extraction](03-content-extraction.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/flow-intake-dark.svg">
    <img src="../images/flow-intake-light.svg" alt="Stage diagram: files to check pass through detect type, malware scan and capture ACL, in that order, and come out as an accepted file or a review item." width="760">
  </picture>
</p>

Intake is the front door. Before any reader opens a file it finds the true type, scans for malware and records
the source's access rules. A file that fails goes to a review queue with a reason; the rest of the batch carries on. The
same two thread files go through here, plus a few small files made on the spot to show what a refusal looks like.

Every output below was captured from a real run on the sample (`scripts/capture_flow.sh`), and a test checks that this page still matches the saved files.

<!-- stage-facts:begin -->
- **In:** The files of the folder.
- **Out:** An accepted file with its hash, true type and access rules, or a review item with a reason.
- **Command:** `./run.sh docs ingest <folder>`
<!-- stage-facts:end -->

## The step guides

<!-- steps:begin -->
Each box has its own guide, with a real input, the exact command, the real output and the proof:

| Step | Guide | What it shows |
|---|---|---|
| 1 | [Detect type](02-intake/01-detect-type.md) | The extension on a file is a claim, not a fact. |
| 2 | [Malware scan](02-intake/02-malware-scan.md) | Every file is scanned before it is read. |
| 3 | [Capture ACL](02-intake/03-capture-acl.md) | A document carries its source's access rules from the first minute: what the manifest says, plus the owner and permission bits on disk. |
<!-- steps:end -->

## Step 1: Detect type

The type is read from the first bytes and the ZIP contents, not from the extension. A PDF renamed `.png` is read as a PDF and the mismatch is noted.

**Input**

The thread's files:

<!-- output: s1-pdf-in -->
```text
examples/flow/input/vendor-risk-review.pdf  (62,955 bytes, sha256 d7cff0c0ce44)
  binary file; the next step shows what is read from it
```

**Reproduce**

```bash
uv run python scripts/flow_probe.py intake-demo --only detect
```

**Output**

True type, a short hash and any note for three files; the third is the PDF under a wrong name:

<!-- output: s2-detect-out -->
```text
malware scanner: none installed (local signature check only)
{"file": "vendor-risk-review.pdf", "true_type": "pdf", "sha256": "d7cff0c0ce44", "notes": [], "stopped": null}
{"file": "acme-supply-agreement-v2.md", "true_type": "markdown", "sha256": "3e54c8af301f", "notes": [], "stopped": null}
{"file": "renamed-scan.png", "true_type": "pdf", "sha256": "d7cff0c0ce44", "notes": ["the extension says '.png' but the content is pdf"], "stopped": null}
```

<!-- graph:begin -->
**In the graph**

Not applicable: The step checks the bytes of a file before it is read; nothing is written to Neo4j.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/frontdoor/types.py`
- Test: `tests/unit/test_docint_protect.py`

## Step 2: Malware scan

Every file gets the local signature checks (test virus, executable program, PDF with active content, macros) and, when ClamAV is installed, a real scan. An unscanned file is held, not trusted.

**Input**

The clean PDF, plus two files made while the command runs: a text file holding the standard EICAR antivirus test string, and a Windows program named `tool.pdf`. The test string is never stored in the repository.

**Reproduce**

```bash
uv run python scripts/flow_probe.py intake-demo --only malware
```

**Output**

The clean file passes, the other two are stopped with the reason:

<!-- output: s2-malware-out -->
```text
malware scanner: none installed (local signature check only)
{"file": "vendor-risk-review.pdf", "true_type": "pdf", "sha256": "d7cff0c0ce44", "notes": [], "stopped": null}
{"file": "invoice.txt", "true_type": "text", "sha256": "275a021bbfb6", "notes": [], "stopped": "matches the EICAR antivirus test signature"}
{"file": "tool.pdf", "true_type": "unknown", "sha256": "ce042f8f996b", "notes": ["the extension says '.pdf' but the content is unknown"], "stopped": "is an executable program, not a document"}
```

> ClamAV is not installed on this machine, so the first line says so and only the local signature check ran. The ClamAV adapter is tested against a fake program.

<!-- graph:begin -->
**In the graph**

Not applicable: The step scans the bytes of a file before it is read; nothing is written to Neo4j.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/frontdoor/scanners.py`, `src/kg_poc/docint/frontdoor/checks.py`
- Test: `tests/unit/test_docint_protect.py`

## Step 3: Capture ACL

The source's access rules are copied onto the document as metadata: what the manifest says, plus the owner and permission bits on disk. They are shown and stored here, and every question is later checked against them ([protection](../protection.md)).

**Input**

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

**Reproduce**

```bash
uv run python scripts/flow_probe.py acl examples/flow/input
```

**Output**

The rules captured for each document:

<!-- output: s2-acl-out -->
```text
{"id": "ACME-SUPPLY@2", "access_rules": ["group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"]}
{"id": "VENDOR-RISK-REVIEW@1", "access_rules": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"]}
```

<!-- graph:begin -->
**In the graph**

Not applicable: The access rules are only captured here; they are stored later as a property of the Document node, which the view of the unified document model shows.
<!-- graph:end -->

**Proof**

- Code: `src/kg_poc/docint/acl.py`
- Test: `tests/unit/test_docint_protect.py`

<!-- stage-graph:begin -->
## In the graph

| Step | Picture | Nodes drawn | Relationships drawn |
|---|---|---|---|
| 1. Detect type | not applicable, see the step | - | - |
| 2. Malware scan | not applicable, see the step | - | - |
| 3. Capture ACL | not applicable, see the step | - | - |
<!-- stage-graph:end -->

## Advantages

- A hostile or broken file fails alone, with a reason a person can act on.
- The access rules travel with the document from the first minute, so the access check on every question has them.
- The true type is checked, so a wrong extension does not send a file to the wrong reader.

## Limits

- Without ClamAV only local signatures are checked; install ClamAV for a real scan.
- This guide asks as a name and groups the caller states (the labeled stated mode); a Keycloak sign-in proves who is asking instead (`docs/sign-in.md`). A document with no `group:`, `user:` or `public` rule is unlabeled and nobody can read it.
- Encrypted files are stopped because they cannot be read without the password; there is no password flow.

## Next steps

[Content extraction](03-content-extraction.md) reads the accepted files.
