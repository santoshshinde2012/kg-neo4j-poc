# Protecting what is read: scanning, access rules and personal data

Three things happen before a file's text reaches an index.

```bash
./run.sh docs redact "Mail anna.berg@abc.example or call +44 20 7946 0958; sales@abc.example stays"
./run.sh docs ingest
./run.sh docs show --doc ACME-SUPPLY@1
```

## Malware scan at the front door

The front door runs a chain of checks, in order (size, local signatures, password protection) and then, when one is configured, a scanner. `ClamAvScanner` runs `clamscan` with a fixed argument list. Exit 0 lets the file through, exit 1 rejects it with the signature name, and any other result (the program is missing, it timed out, it failed) holds the file: a file that could not be scanned is not treated as clean. `KG_MALWARE_SCANNER` chooses: `auto` uses ClamAV when `clamscan` is installed and otherwise keeps only the local signature check, `clamav` requires it, `signature` never calls it, and `stub` (`StubScanner`) scans nothing and exists for tests. Another engine is another class with the same two members.

## Source access rules are captured, not enforced

At intake each document gets the access rules of its source as metadata: the `acl` list in `manifest.json` (for example `["group:procurement"]`) and the owner and permission bits of the file (`fs-owner:`, `fs-mode:`). `docs show --doc ID` prints them. Nothing in this proof of concept decides who may see an answer; that is a separate access-control article and proof of concept, and it can read these values.

## Personal data is masked before the indexes

`PatternRedactor` applies the registered detectors (`EmailDetector`, `CardNumberDetector`, `IbanDetector`, `NationalIdDetector`, `PhoneDetector`) to every block, table cell and caption before sections and chunks are built, so the keyword index, the vector index and the graph never see the original. Cards and IBANs must pass their checksums, so ordinary numbers are left alone. A personal mailbox keeps its domain (`[email]@abc.example`); a role mailbox such as `sales@` or `procurement@` is a business contact and stays. The original is not changed: it stays in the source file, and the document record keeps only kinds and counts (`pii_masked`), never values. `KG_PII=off` turns masking off.

## Limits

- ClamAV is not installed on the machine this was built on, so the adapter is tested with a fake program only.
- Detectors are patterns with checksums. They do not find names in free text; a model-based detector would be another `PiiDetector`.
- The national id shape is the US social security number; other countries add a detector.
