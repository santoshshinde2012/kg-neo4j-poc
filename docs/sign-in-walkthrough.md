# Sign-in walkthrough

This page signs real users in through Keycloak and shows, with the real output of each command, that the same question gets different answers for different people, that removing someone from a group takes effect on their next request, and that a change of rights at the source is picked up without reading the documents again. The setup and every setting are in [sign-in.md](sign-in.md).

Every output below was saved by `./scripts/capture_sign_in.sh`. The demo users (santosh, leo, ravi, dana) and their passwords are made-up values of the local realm file.

## Before you start

- Docker, uv and the project set up as in the [README](../README.md).
- `./run.sh auth init` once, to create `.env` with random Keycloak secrets.
- The capture deletes the POC data in Neo4j and puts the one-PDF state back at the end.

Next: [Step 1: Start Keycloak](#step-1-start-keycloak).

## Step 1: Start Keycloak

Previous: [Before you start](#before-you-start). Next: [Step 2: Load the documents](#step-2-load-the-documents).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-start-dark.svg">
    <img src="images/sign-in/sign-in-start-light.svg" alt="Step diagram: Docker Compose starts Keycloak with the realm file, and the health check waits until it answers." width="760">
  </picture>
</p>

Keycloak runs from Docker Compose, in the `auth-dev` profile: a pinned image, the realm file mounted for import, and a health check that the command waits for. `auth status` shows the container and the issuer address.

**Input**

The `.env` file with the Keycloak secrets (`./run.sh auth init` fills them at random) and `deploy/keycloak/kgpoc-realm.json`.

**Run**

```bash
./run.sh auth up
./run.sh auth status
```

**Output**

<!-- output: s01-auth-up -->
```text
 Container kg-neo4j-poc-keycloak-dev-1 Running 
 Container kg-neo4j-poc-keycloak-dev-1 Waiting 
 Container kg-neo4j-poc-keycloak-dev-1 Healthy 
Keycloak (dev) is up: issuer http://127.0.0.1:18080/realms/kgpoc  (admin console: http://127.0.0.1:18080/admin/)
```

<!-- output: s01-auth-status -->
```text
NAME                          IMAGE                                                                                                      COMMAND                  SERVICE        CREATED       STATUS                 PORTS
kg-neo4j-poc-keycloak-dev-1   quay.io/keycloak/keycloak:26.8.2@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3   "/opt/keycloak/bin/k…"   keycloak-dev   3 hours ago   Up 3 hours (healthy)   127.0.0.1:18080->8080/tcp
issuer: http://127.0.0.1:18080/realms/kgpoc
```

Not applicable: Keycloak keeps its users and groups in its own store; nothing is written to Neo4j.

**Limits.** This is the development profile on one machine (http on 127.0.0.1). The production profile runs Keycloak on PostgreSQL and needs https in front of it; see [sign-in.md](sign-in.md#run-keycloak-with-docker-compose).

## Step 2: Load the documents

Previous: [Step 1: Start Keycloak](#step-1-start-keycloak). Next: [Step 3: Sign in on the command line](#step-3-sign-in-on-the-command-line).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-corpus-dark.svg">
    <img src="images/sign-in/sign-in-corpus-light.svg" alt="Step diagram: The eight documents are ingested, indexed and turned into a graph; each keeps the rights its source gave it." width="760">
  </picture>
</p>

The walkthrough asks questions of the eight sample documents. Each one keeps the rights its source gave it, from the manifest: the Vendor Risk Register is for `group:risk` and `group:procurement`, the contracts for procurement and legal, the vendor master data for procurement and finance.

**Input**

The corpus in `data/docint/corpus` and its `manifest.json`.

**Run**

```bash
./run.sh docs ingest
./run.sh docs index
./run.sh docs graph build
```

**Output**

<!-- output: s02-ingest -->
```text
documents read: 8, sent to review: 0
  ACME-SUPPLY@1          markdown valid 2026-01-01 to 2026-06-30     4 sections, 6 chunks, 1 artifacts
  ACME-SUPPLY@2          markdown valid 2026-07-01 to now            5 sections, 6 chunks, 1 artifacts
  GLOBEX-ORION@1         markdown valid 2026-03-01 to now            3 sections, 3 chunks, 0 artifacts
  ORION-SUPPLIER@1       markdown valid 2026-03-01 to now            3 sections, 3 chunks, 0 artifacts
  PROCUREMENT-POLICY@1   markdown valid 2026-01-01 to 2026-03-31     5 sections, 4 chunks, 1 artifacts
  PROCUREMENT-POLICY@2   markdown valid 2026-04-01 to now            5 sections, 4 chunks, 1 artifacts
  VENDOR-MASTER@1        markdown valid 2026-10-01 to now            2 sections, 2 chunks, 1 artifacts
  VENDOR-RISKS@1         markdown valid 2026-11-01 to now            2 sections, 2 chunks, 1 artifacts
store: Document 8, Section 29, Chunk 30, Table 6, Figure 0, Form 0, NEXT 22
integrity: ok (4 rules)
```

<!-- output: s02-index -->
```text
embedded 29 chunks with hashing-256 (256 dimensions); 1 hidden chunks left out
```

<!-- output: s02-graph -->
```text
graph run graph-6a5657628e (extractor rules, cache hits 0)
entities: Amount 4, Clause 15, Contract 3, Department 2, Location 2, Obligation 5, Organization 5, Person 1, Policy 1, Product 2, Project 1, Regulation 1, Risk 4
mentions 112, facts 43, SAME_AS 3, REFERS_TO 9, waiting for review 1
  same: ABC Limited = ABC Ltd (layer 2, same tax_id GB123456789, 0.99, by system)  [sameas:organization:abc-limited>organization:abc-ltd]
  same: Globex = Globex Inc (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:globex>organization:globex-inc]
  same: Globex = Globex Incorporated (layer 4, judge: same name apart from the legal suffix, 1.00, by judge)  [sameas:organization:globex>organization:globex-incorporated]
  review: organization:delta-gmbh ~ organization:delta-logistics-gmbh: one name contains the other (shared neighbors: 1)
left out by the checker: 0
  unresolved reference: ACME-SUPPLY@1: 'Annex A' points at nothing in the corpus
  unresolved reference: ACME-SUPPLY@2: 'Annex A' points at nothing in the corpus
integrity: ok (4 rules)
communities: 4 built, 26 entities grouped
```

Not applicable: this step loads the same corpus that the [document walkthrough](document-walkthrough.md#step-9-look-at-it-in-neo4j) draws in Neo4j Browser; signing in changes who may read it, not what is stored.

**Limits.** The capture deletes the POC data first (`./run.sh reset`), so run it on a machine where that is fine.

## Step 3: Sign in on the command line

Previous: [Step 2: Load the documents](#step-2-load-the-documents). Next: [Step 4: Ask as the signed-in user](#step-4-ask-as-the-signed-in-user).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-login-dark.svg">
    <img src="images/sign-in/sign-in-login-light.svg" alt="Step diagram: A device code is approved in the browser, the new token is checked, and the tokens go to the Keychain." width="760">
  </picture>
</p>

`auth login` asks Keycloak for a device code and prints where to approve it. The user opens the page, signs in and approves; the program never sees the password. The new access token is checked like any other (signature, issuer, audience, expiry), then the tokens go to the macOS Keychain. In the capture, a scripted browser approves the login as santosh with the realm's made-up demo password.

**Input**

A person at the terminal, and a browser for the approval. `--browser` uses a browser login with PKCE on a 127.0.0.1 port instead.

**Run**

```bash
./run.sh auth login
./run.sh auth whoami
```

**Output**

<!-- output: s03-login -->
```text
To sign in, open this page in a browser and approve the login:
  http://127.0.0.1:18080/realms/kgpoc/device?user_code=YXTV-WLKI
and check that it shows the code YXTV-WLKI (valid for 10 minutes).
Waiting for approval...
signed in as santosh (id 9fa093fb-c563-433c-a760-4f5db16a42f8)
groups:  /procurement
issuer:  http://127.0.0.1:18080/realms/kgpoc
client:  kgpoc-cli
access token valid until 2026-12-02 00:25:46 IST (renewed on use while the session lasts)
```

<!-- output: s03-whoami -->
```text
signed in as santosh (id 9fa093fb-c563-433c-a760-4f5db16a42f8)
groups:  /procurement
issuer:  http://127.0.0.1:18080/realms/kgpoc
client:  kgpoc-cli
access token valid until 2026-12-02 00:25:46 IST (renewed on use while the session lasts)
```

Not applicable: signing in writes to the Keychain, not to Neo4j.

**Limits.** The device code is valid for ten minutes. Only one sign-in per issuer and client is kept on a machine.

## Step 4: Ask as the signed-in user

Previous: [Step 3: Sign in on the command line](#step-3-sign-in-on-the-command-line). Next: [Step 5: Start the HTTP API](#step-5-start-the-http-api).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-ask-dark.svg">
    <img src="images/sign-in/sign-in-ask-light.svg" alt="Step diagram: The signed-in user's groups become the rights the question is asked with, and only those documents are read." width="760">
  </picture>
</p>

With no `--user`, a question is asked as the signed-in user: santosh's group `/procurement` becomes `group:procurement`, which may read the Vendor Risk Register. A name typed with `--user` still works for offline and development use, but it is labeled as stated (not verified), and the audit trail records it that way. After `auth logout` there is no identity left, so the question is refused.

**Input**

A question, and the sign-in of the previous step.

**Run**

```bash
./run.sh docs ask "What is the single-source risk for Widget-X?"
./run.sh docs ask "What is the single-source risk for Widget-X?" --user leo --group legal
./run.sh auth logout
./run.sh docs ask "What is the single-source risk for Widget-X?"
```

**Output**

<!-- output: s04-ask -->
```text
[ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

Replace single source for Widget-X | Procurement | 2026-12-15 [E1] - Single-source supply: Widget-X comes only from ABC Ltd. - Price changes: the supply agreement moved Widget-X from USD 12.00 to USD 13.50 on 1 July 2026. [E2]

Sources:
  [E1] Vendor Risk Register 1, page 1, Open actions (valid from 2026-11-01)
  [E2] Vendor Risk Register 1, page 1, Main risks across vendor contracts (valid from 2026-11-01)
```

<!-- output: s04-stated -->
```text
note: asking as 'leo' as stated (not verified; offline and development use). Sign in with ./run.sh auth login for a checked identity.
[COULD NOT ANSWER]  route: simple_fact (a single fact is found by search and re-rank)

I could not find this. I looked in documents (rerank search).
  Why: the information is not in the documents

Related, not an answer:
  [E1] Supplier Services Contract for Project Orion 1, page 1, 1. Scope (valid from 2026-03-01): This contract is between Acme Corp and A.B.C. Ltd for Project Orion. The Supplier provides Widget-X 
  [E2] Acme Supply Agreement 1, page 1, 1. Parties (valid from 2026-01-01 to 2026-06-30): This agreement is made between Acme Corp ("the Customer") and ABC Ltd ("the Supplier"). It covers th
  [E3] Acme Supply Agreement 1, page 1, 2. Products and price (valid from 2026-01-01 to 2026-06-30): Table with 2 rows. Columns: Product, Unit price (USD), Minimum order.
Widget-X | 12.00 | 500
Sensor-

Ask with other words, name the document, or send the file that holds the answer.
```

<!-- output: s04-logout -->
```text
signed out
```

<!-- output: s04-after-logout -->
```text
error: not signed in; sign in with ./run.sh auth login (or uv run kgpoc auth login)
```

Not applicable: a question reads the graph and writes nothing to it.

**Limits.** `KG_AUTH=oidc` refuses stated names altogether; the default `auto` allows them with the note shown here.

## Step 5: Start the HTTP API

Previous: [Step 4: Ask as the signed-in user](#step-4-ask-as-the-signed-in-user). Next: [Step 6: The same question, four users](#step-6-the-same-question-four-users).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-api-dark.svg">
    <img src="images/sign-in/sign-in-api-light.svg" alt="Step diagram: Every request carries a bearer token; a missing or bad token is refused with 401 before anything is read." width="760">
  </picture>
</p>

`./run.sh api` serves the same questions over HTTP. Every request but the health check needs a bearer token from the realm; a missing or bad token gets 401 and a short reason, never more. Here it runs with `KG_MEMBERSHIP=live`, so each request also reads the user's current groups from Keycloak through the `kgpoc-sync` account. The probe then signs in four demo users with device logins, approved in the scripted browser, and keeps their tokens for this run only.

**Input**

Keycloak and Neo4j up, and the four demo users of the realm.

**Run**

```bash
KG_MEMBERSHIP=live KG_MEMBERSHIP_TTL=0 ./run.sh api &
curl -s http://127.0.0.1:18000/healthz
uv run python scripts/sign_in_probe.py raw-ask "" "What is the single-source risk for Widget-X?"
uv run python scripts/sign_in_probe.py raw-ask not-a-token "What is the single-source risk for Widget-X?"
uv run python scripts/sign_in_probe.py token santosh leo ravi dana
uv run python scripts/sign_in_probe.py whoami ravi
```

**Output**

<!-- output: s05-health -->
```text
{"status":"ok"}
```

<!-- output: s05-no-token -->
```text
HTTP 401  sign-in needed: no token
```

<!-- output: s05-bad-token -->
```text
HTTP 401  sign-in needed: malformed
```

<!-- output: s05-sign-in -->
```text
santosh: signed in with a device login, approved in the browser (the token is kept for this run only)
leo: signed in with a device login, approved in the browser (the token is kept for this run only)
ravi: signed in with a device login, approved in the browser (the token is kept for this run only)
dana: signed in with a device login, approved in the browser (the token is kept for this run only)
```

<!-- output: s05-whoami -->
```text
HTTP 200
{
  "user": "ravi",
  "groups": [
    "risk"
  ],
  "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)",
  "basis": "token",
  "membership": "live"
}
```

Not applicable: the API reads the graph and writes nothing to it.

**Limits.** It listens on 127.0.0.1 only. Serving other machines needs an https issuer and TLS in front of the API; see [sign-in.md](sign-in.md#the-http-api).

## Step 6: The same question, four users

Previous: [Step 5: Start the HTTP API](#step-5-start-the-http-api). Next: [Step 7: A user is removed mid-session](#step-7-a-user-is-removed-mid-session).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-users-dark.svg">
    <img src="images/sign-in/sign-in-users-light.svg" alt="Step diagram: Four users ask the same question; each answer is built only from the documents that user may read." width="760">
  </picture>
</p>

santosh (procurement) and ravi (risk) get the answer from the Vendor Risk Register. leo (legal) and dana (finance/ap) are told the information is not in the documents they may read: nothing from the register reaches their answers, not even as a related item. The second question shows that groups do not inherit: dana is in `/finance/ap`, and the vendor master data is for `group:finance`, so she does not see it, while santosh does.

**Input**

The four tokens of the previous step and two questions.

**Run**

```bash
uv run python scripts/sign_in_probe.py ask "What is the single-source risk for Widget-X?" santosh leo ravi dana
uv run python scripts/sign_in_probe.py ask "What is the Tax ID of Delta Logistics GmbH?" santosh dana
```

**Output**

<!-- output: s06-risk -->
```text
question: What is the single-source risk for Widget-X?
santosh HTTP 200  ANSWER
        sources: VENDOR-RISKS@1
        answer:  Replace single source for Widget-X | Procurement | 2026-12-15 [E1] - Single-source supply: Widget...
leo     HTTP 200  COULD NOT ANSWER
        sources: (none)
        answer:  I could not find this. I looked in documents (rerank search).
ravi    HTTP 200  ANSWER
        sources: VENDOR-RISKS@1
        answer:  Replace single source for Widget-X | Procurement | 2026-12-15 [E1] - Single-source supply: Widget...
dana    HTTP 200  COULD NOT ANSWER
        sources: (none)
        answer:  I could not find this. I looked in documents (rerank search).
```

<!-- output: s06-master -->
```text
question: What is the Tax ID of Delta Logistics GmbH?
santosh HTTP 200  ANSWER
        sources: VENDOR-MASTER@1
        answer:  Delta Logistics GmbH, Tax ID: DE811234567 (table with columns Vendor, Tax ID, Contact) [E1]
dana    HTTP 200  COULD NOT ANSWER
        sources: (none)
        answer:  I could not find this. I looked in documents (rerank search).
```

Not applicable: the questions read the graph and write nothing to it.

**Limits.** The answer text is cut to one line here; `--json` on `docs ask`, or the API reply, has all of it.

## Step 7: A user is removed mid-session

Previous: [Step 6: The same question, four users](#step-6-the-same-question-four-users). Next: [Step 8: The source changes a document's rights](#step-8-the-source-changes-a-documents-rights).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-removal-dark.svg">
    <img src="images/sign-in/sign-in-removal-light.svg" alt="Step diagram: An administrator removes ravi from /risk; his next request, with the same token, no longer sees the register." width="760">
  </picture>
</p>

An administrator removes ravi from `/risk` in Keycloak. ravi keeps the same token, which still says `/risk`, but with `KG_MEMBERSHIP=live` the API reads his groups on every request, so his next question no longer sees the register. Added back, he sees it again. With the default `KG_MEMBERSHIP=token`, the change applies when the access token expires (five minutes in this realm).

**Input**

ravi's token from step 5, and the administrator account of the Keycloak server.

**Run**

```bash
uv run python scripts/sign_in_probe.py group ravi remove /risk
uv run python scripts/sign_in_probe.py ask "What is the single-source risk for Widget-X?" ravi
uv run python scripts/sign_in_probe.py group ravi add /risk
uv run python scripts/sign_in_probe.py ask "What is the single-source risk for Widget-X?" ravi
```

**Output**

<!-- output: s07-remove -->
```text
Keycloak: ravi removed from /risk by the administrator
Keycloak: ravi is now in (no groups)
```

<!-- output: s07-ask -->
```text
question: What is the single-source risk for Widget-X?
ravi    HTTP 200  COULD NOT ANSWER
        sources: (none)
        answer:  I could not find this. I looked in documents (rerank search).
```

<!-- output: s07-add -->
```text
Keycloak: ravi added to /risk by the administrator
Keycloak: ravi is now in /risk
```

<!-- output: s07-ask-again -->
```text
question: What is the single-source risk for Widget-X?
ravi    HTTP 200  ANSWER
        sources: VENDOR-RISKS@1
        answer:  Replace single source for Widget-X | Procurement | 2026-12-15 [E1] - Single-source supply: Widget...
```

Not applicable: group membership lives in Keycloak, not in Neo4j.

**Limits.** `KG_MEMBERSHIP_TTL=0` reads Keycloak on every request; the default 30 seconds reuses a read for that long. A disabled account gets 403.

## Step 8: The source changes a document's rights

Previous: [Step 7: A user is removed mid-session](#step-7-a-user-is-removed-mid-session). Next: [Step 9: The audit trail](#step-9-the-audit-trail).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-rights-dark.svg">
    <img src="images/sign-in/sign-in-rights-light.svg" alt="Step diagram: The source gives legal access to the register; acl-refresh updates only the stored rights." width="760">
  </picture>
</p>

The source now also gives legal access to the Vendor Risk Register. `docs acl-refresh` reads the rights from the source again and updates only the stored rights, without reading the text; `--dry-run` shows the change first. leo's next question gets the register. Putting the source back and refreshing again takes it away.

**Input**

A copy of the corpus that the capture makes in `results/sign-in/corpus` (not kept in git), whose manifest adds `group:legal` to the register; then the original corpus.

**Run**

```bash
./run.sh docs acl-refresh results/sign-in/corpus --dry-run
./run.sh docs acl-refresh results/sign-in/corpus --by "the sign-in walkthrough"
uv run python scripts/sign_in_probe.py ask "What is the single-source risk for Widget-X?" leo
./run.sh docs acl-refresh data/docint/corpus --by "the sign-in walkthrough"
uv run python scripts/sign_in_probe.py ask "What is the single-source risk for Widget-X?" leo
```

**Output**

<!-- output: s08-dry-run -->
```text
would update VENDOR-RISKS@1: group:risk, group:procurement, fs-owner:santosh, fs-mode:-rw-r--r-- -> group:risk, group:procurement, group:legal, fs-owner:santosh, fs-mode:-rw-r--r--
  added:   group:legal
1 changed, 7 unchanged
```

<!-- output: s08-refresh -->
```text
updated VENDOR-RISKS@1: group:risk, group:procurement, fs-owner:santosh, fs-mode:-rw-r--r-- -> group:risk, group:procurement, group:legal, fs-owner:santosh, fs-mode:-rw-r--r--
  added:   group:legal
1 changed, 7 unchanged
```

<!-- output: s08-ask -->
```text
question: What is the single-source risk for Widget-X?
leo     HTTP 200  ANSWER
        sources: VENDOR-RISKS@1
        answer:  Replace single source for Widget-X | Procurement | 2026-12-15 [E1] - Single-source supply: Widget...
```

<!-- output: s08-restore -->
```text
updated VENDOR-RISKS@1: group:risk, group:procurement, group:legal, fs-owner:santosh, fs-mode:-rw-r--r-- -> group:risk, group:procurement, fs-owner:santosh, fs-mode:-rw-r--r--
  removed: group:legal
1 changed, 7 unchanged
```

<!-- output: s08-ask-again -->
```text
question: What is the single-source risk for Widget-X?
leo     HTTP 200  COULD NOT ANSWER
        sources: (none)
        answer:  I could not find this. I looked in documents (rerank search).
```

Not applicable: only the `acl` property of one Document node changes; the nodes and relationships the views draw stay the same.

**Limits.** The rights are read from the manifest and the file's owner and mode. A source system with its own permissions needs its own reader.

## Step 9: The audit trail

Previous: [Step 8: The source changes a document's rights](#step-8-the-source-changes-a-documents-rights). Next: [Step 10: Clean up](#step-10-clean-up).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-audit-dark.svg">
    <img src="images/sign-in/sign-in-audit-light.svg" alt="Step diagram: Each question records who asked, as whom, how that was proven, and the ids of what was withheld." width="760">
  </picture>
</p>

Every question leaves an `ask` event with who asked (`caller`: the Keycloak user id and session), who it was asked as, and how that was proven (`basis`: `token` or `stated`). Every withheld document leaves an `access_denied` event with its id only, never its text. Each rights change leaves an `acl_change` event with the before and after.

**Input**

The questions and changes of the steps above.

**Run**

```bash
./run.sh docs audit --action ask
./run.sh docs audit --action access_denied
./run.sh docs audit --action acl_change
```

**Output**

<!-- output: s09-audit-ask -->
```text
audit trail: 12 events
  2026-12-01T18:51:00+00:00  santosh  ask       A0001-927000  {"basis": "token", "caller": "santosh (id 9fa093fb-c563-433c-a760-4f5db16a42f8, client kgpoc-cli, session v4b4EOtfoEzYFXUgGXKtyFg6)", "cause": "", "claims": 2, "elapsed_ms": 775.63, "groups": ["procurement"], "membership": "token", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "ANSWER", "sources": ["VENDOR-RISKS@1"], "unsupported": 0}
  2026-12-01T18:51:07+00:00  leo      ask       A0001-699000  {"basis": "stated", "caller": "local account santosh", "cause": "NOT_IN_DOCUMENTS", "claims": 0, "elapsed_ms": 257.3, "groups": ["legal"], "membership": "", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "DECLINE", "sources": [], "unsupported": 0}
  2026-12-01T18:52:02+00:00  santosh  ask       A0001-902000  {"basis": "token", "caller": "santosh (id 9fa093fb-c563-433c-a760-4f5db16a42f8, client kgpoc-cli, session Xt25N8klfqGLKl66cQBX8z89)", "cause": "", "claims": 2, "elapsed_ms": 313.74, "groups": ["procurement"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "ANSWER", "sources": ["VENDOR-RISKS@1"], "unsupported": 0}
  2026-12-01T18:52:03+00:00  leo      ask       A0002-863000  {"basis": "token", "caller": "leo (id b5191f30-5406-4489-818c-d5c4e61d1e53, client kgpoc-cli, session I9iwZUn6o_rIlhkMtS7YlGK8)", "cause": "NOT_IN_DOCUMENTS", "claims": 0, "elapsed_ms": 562.05, "groups": ["legal"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "DECLINE", "sources": [], "unsupported": 0}
  2026-12-01T18:52:03+00:00  ravi     ask       A0003-320000  {"basis": "token", "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)", "cause": "", "claims": 2, "elapsed_ms": 202.75, "groups": ["risk"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "ANSWER", "sources": ["VENDOR-RISKS@1"], "unsupported": 0}
  2026-12-01T18:52:03+00:00  dana     ask       A0004-705000  {"basis": "token", "caller": "dana (id 0617e1b2-861d-4be5-a6eb-97044e066332, client kgpoc-cli, session IztqVRf7-vQeKe862Dm9VWvj)", "cause": "NOT_IN_DOCUMENTS", "claims": 0, "elapsed_ms": 272.4, "groups": ["finance/ap"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "DECLINE", "sources": [], "unsupported": 0}
  2026-12-01T18:52:06+00:00  santosh  ask       A0005-578000  {"basis": "token", "caller": "santosh (id 9fa093fb-c563-433c-a760-4f5db16a42f8, client kgpoc-cli, session Xt25N8klfqGLKl66cQBX8z89)", "cause": "", "claims": 1, "elapsed_ms": 383.68, "groups": ["procurement"], "membership": "live", "path": "sheet", "question": "What is the Tax ID of Delta Logistics GmbH?", "rung": "ANSWER", "sources": ["VENDOR-MASTER@1"], "unsupported": 0}
  2026-12-01T18:52:07+00:00  dana     ask       A0006-789000  {"basis": "token", "caller": "dana (id 0617e1b2-861d-4be5-a6eb-97044e066332, client kgpoc-cli, session IztqVRf7-vQeKe862Dm9VWvj)", "cause": "NOT_IN_DOCUMENTS", "claims": 0, "elapsed_ms": 273.04, "groups": ["finance/ap"], "membership": "live", "path": "simple_fact", "question": "What is the Tax ID of Delta Logistics GmbH?", "rung": "DECLINE", "sources": [], "unsupported": 0}
  2026-12-01T18:52:12+00:00  ravi     ask       A0007-781000  {"basis": "token", "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)", "cause": "NOT_IN_DOCUMENTS", "claims": 0, "elapsed_ms": 181.46, "groups": [], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "DECLINE", "sources": [], "unsupported": 0}
  2026-12-01T18:52:18+00:00  ravi     ask       A0008-249000  {"basis": "token", "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)", "cause": "", "claims": 2, "elapsed_ms": 75.83, "groups": ["risk"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "ANSWER", "sources": ["VENDOR-RISKS@1"], "unsupported": 0}
  2026-12-01T18:52:39+00:00  leo      ask       A0009-397000  {"basis": "token", "caller": "leo (id b5191f30-5406-4489-818c-d5c4e61d1e53, client kgpoc-cli, session I9iwZUn6o_rIlhkMtS7YlGK8)", "cause": "", "claims": 2, "elapsed_ms": 111.19, "groups": ["legal"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "ANSWER", "sources": ["VENDOR-RISKS@1"], "unsupported": 0}
  2026-12-01T18:52:48+00:00  leo      ask       A0010-380000  {"basis": "token", "caller": "leo (id b5191f30-5406-4489-818c-d5c4e61d1e53, client kgpoc-cli, session I9iwZUn6o_rIlhkMtS7YlGK8)", "cause": "NOT_IN_DOCUMENTS", "claims": 0, "elapsed_ms": 190.0, "groups": ["legal"], "membership": "live", "path": "simple_fact", "question": "What is the single-source risk for Widget-X?", "rung": "DECLINE", "sources": [], "unsupported": 0}
```

<!-- output: s09-audit-denied -->
```text
audit trail: 10 events
  2026-12-01T18:51:07+00:00  leo      access_denied document  {"basis": "stated", "caller": "local account santosh", "count": 2, "groups": ["legal"], "ids": ["VENDOR-MASTER@1", "VENDOR-RISKS@1"], "membership": "", "reason": "no matching access rule"}
  2026-12-01T18:52:02+00:00  leo      access_denied document  {"basis": "token", "caller": "leo (id b5191f30-5406-4489-818c-d5c4e61d1e53, client kgpoc-cli, session I9iwZUn6o_rIlhkMtS7YlGK8)", "count": 2, "groups": ["legal"], "ids": ["VENDOR-MASTER@1", "VENDOR-RISKS@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:03+00:00  ravi     access_denied document  {"basis": "token", "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)", "count": 5, "groups": ["risk"], "ids": ["ACME-SUPPLY@1", "ACME-SUPPLY@2", "GLOBEX-ORION@1", "ORION-SUPPLIER@1", "VENDOR-MASTER@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:03+00:00  dana     access_denied document  {"basis": "token", "caller": "dana (id 0617e1b2-861d-4be5-a6eb-97044e066332, client kgpoc-cli, session IztqVRf7-vQeKe862Dm9VWvj)", "count": 6, "groups": ["finance/ap"], "ids": ["ACME-SUPPLY@1", "ACME-SUPPLY@2", "GLOBEX-ORION@1", "ORION-SUPPLIER@1", "VENDOR-MASTER@1", "VENDOR-RISKS@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:06+00:00  dana     access_denied document  {"basis": "token", "caller": "dana (id 0617e1b2-861d-4be5-a6eb-97044e066332, client kgpoc-cli, session IztqVRf7-vQeKe862Dm9VWvj)", "count": 6, "groups": ["finance/ap"], "ids": ["ACME-SUPPLY@1", "ACME-SUPPLY@2", "GLOBEX-ORION@1", "ORION-SUPPLIER@1", "VENDOR-MASTER@1", "VENDOR-RISKS@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:06+00:00  dana     access_denied table  {"basis": "token", "caller": "dana (id 0617e1b2-861d-4be5-a6eb-97044e066332, client kgpoc-cli, session IztqVRf7-vQeKe862Dm9VWvj)", "count": 1, "groups": ["finance/ap"], "ids": ["VENDOR-MASTER@1:a1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:12+00:00  ravi     access_denied document  {"basis": "token", "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)", "count": 6, "groups": [], "ids": ["ACME-SUPPLY@1", "ACME-SUPPLY@2", "GLOBEX-ORION@1", "ORION-SUPPLIER@1", "VENDOR-MASTER@1", "VENDOR-RISKS@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:18+00:00  ravi     access_denied document  {"basis": "token", "caller": "ravi (id f5869ab0-f26b-4a0b-afbd-c89f8d7db08d, client kgpoc-cli, session hkcHQGbbK8pPsrFmsQ5X2Zx-)", "count": 5, "groups": ["risk"], "ids": ["ACME-SUPPLY@1", "ACME-SUPPLY@2", "GLOBEX-ORION@1", "ORION-SUPPLIER@1", "VENDOR-MASTER@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:39+00:00  leo      access_denied document  {"basis": "token", "caller": "leo (id b5191f30-5406-4489-818c-d5c4e61d1e53, client kgpoc-cli, session I9iwZUn6o_rIlhkMtS7YlGK8)", "count": 1, "groups": ["legal"], "ids": ["VENDOR-MASTER@1"], "membership": "live", "reason": "no matching access rule"}
  2026-12-01T18:52:48+00:00  leo      access_denied document  {"basis": "token", "caller": "leo (id b5191f30-5406-4489-818c-d5c4e61d1e53, client kgpoc-cli, session I9iwZUn6o_rIlhkMtS7YlGK8)", "count": 2, "groups": ["legal"], "ids": ["VENDOR-MASTER@1", "VENDOR-RISKS@1"], "membership": "live", "reason": "no matching access rule"}
```

<!-- output: s09-audit-acl -->
```text
audit trail: 2 events
  2026-12-01T18:52:35+00:00  the sign-in walkthrough acl_change VENDOR-RISKS@1  {"added": ["group:legal"], "after": ["group:risk", "group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "before": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "removed": []}
  2026-12-01T18:52:45+00:00  the sign-in walkthrough acl_change VENDOR-RISKS@1  {"added": [], "after": ["group:risk", "group:procurement", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "before": ["group:risk", "group:procurement", "group:legal", "fs-owner:santosh", "fs-mode:-rw-r--r--"], "removed": ["group:legal"]}
```

Not applicable: the audit trail is a file of events, not part of the graph.

**Limits.** Times are UTC. The trail is a local file; shipping it to a log store is part of [operations.md](operations.md).

## Step 10: Clean up

Previous: [Step 9: The audit trail](#step-9-the-audit-trail). Next: [What this shows](#what-this-shows).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sign-in/sign-in-finish-dark.svg">
    <img src="images/sign-in/sign-in-finish-light.svg" alt="Step diagram: The tokens are deleted, the API stops, and Neo4j goes back to the one-PDF state." width="760">
  </picture>
</p>

The capture stops the API, signs out, and deletes the demo tokens. Then it puts Neo4j back in the state the [one-PDF journey](one-pdf-journey.md) shows, because the Neo4j volume is shared by every clone of the project. Keycloak keeps running; `./run.sh auth down` stops it.

**Input**

The demo tokens and the running API.

**Run**

```bash
uv run python scripts/sign_in_probe.py forget
```

**Output**

<!-- output: s10-forget -->
```text
the demo tokens are deleted
```

Not applicable: the one-PDF state is described and drawn in [the one-PDF journey](one-pdf-journey.md).

**Limits.** `./scripts/capture_sign_in.sh` runs every step of this page and saves the outputs; a test keeps the page equal to them.

## What this shows

Previous: [Step 10: Clean up](#step-10-clean-up). Next: [Sign-in with Keycloak](sign-in.md).

- Who is asking is proven by a token from Keycloak, checked on every request; a typed name is labeled as stated.
- The same question gives each user only what that user may read, and nothing carries over between requests.
- A group change in Keycloak applies on the next request (live) or when the token expires (token).
- A rights change at the source applies on the next question after `docs acl-refresh`.
- The audit trail says who asked, as whom, how that was proven, and what was withheld, by id.

What is still not covered is listed in [sign-in.md](sign-in.md#limits).
