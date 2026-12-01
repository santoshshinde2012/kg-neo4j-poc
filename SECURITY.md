# Security policy

This is a local proof of concept. It runs Neo4j on `127.0.0.1` with a development-only password, and it is not meant
to be exposed to a network or used with real data. Settings validation refuses the development password for any
host other than localhost.

## Reporting a problem

If you find a security problem in the code, the Docker setup or the dependencies:

1. Report it privately: open <https://github.com/santoshshinde2012/kg-neo4j-poc/security/advisories/new> (the
   "Report a vulnerability" button on the Security tab). Only the maintainer can read the report. Include the area, the
   steps to reproduce and the version; leave out real secrets and personal data.
2. If you cannot use that page, open an issue at <https://github.com/santoshshinde2012/kg-neo4j-poc/issues> titled
   "Security" that names the area only. The maintainer will reply there to arrange a private way to share the rest.

There is no bug bounty, and fixes are made on a best-effort basis. Only the latest commit on `main` is supported.

## What is in scope

- Cypher or command injection through question text, dataset files or settings.
- A question that reads a document its access rules do not allow, or an answer, count or summary that reveals one.
- Personal data that survives masking into an index, an answer or the audit trail.
- Text inside a document that makes the system follow it as an instruction.
- Secrets or the development password leaking into logs, output or committed files.
- A pinned dependency or the pinned Neo4j image with a known vulnerability.

The sample manuals, documents, people, brands and products are made up, so there is nothing sensitive in the data.
