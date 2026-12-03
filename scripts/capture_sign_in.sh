#!/usr/bin/env bash
# Run the sign-in walkthrough (docs/sign-in-walkthrough.md) against the local Keycloak and save what the page shows:
# the real output of every step in examples/sign-in/output/ (NAME.txt), and the command of each in steps.tsv. Then it
# copies the outputs into the page (scripts/sync_sign_in.py). A test keeps the page identical to the saved files.
#
# What it changes: it starts Keycloak (./run.sh auth up), deletes the POC data (./run.sh reset) and loads the document
# corpus, signs the demo users in (device logins approved by a scripted browser, with the made-up demo passwords of
# the realm file), starts the HTTP API for the run, removes ravi from /risk and adds him back, and changes the rights
# of one document and changes them back. At the end it signs out, stops the API, deletes the demo tokens, and puts
# Neo4j back in the one-PDF state that docs/one-pdf-journey.md shows (the Neo4j volume is shared by every clone).
set -uo pipefail
export KG_MODELS="${KG_MODELS:-offline}"  # the saved outputs must be the same on every machine
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
unset KG_USER KG_GROUPS  # every question here is asked by a signed-in user, never as a stated name
OUT="$ROOT/examples/sign-in/output"
WORK=results/sign-in
RISK="What is the single-source risk for Widget-X?"
MASTER="What is the Tax ID of Delta Logistics GmbH?"
rm -rf "$OUT" "$WORK"
mkdir -p "$OUT" "$WORK"
: >"$OUT/steps.tsv"
: >"$OUT/exit-codes.tsv"

# step NAME COMMAND...   saves the arguments to steps.tsv and stdout plus stderr to NAME.txt. A non-zero exit is
# recorded, not fatal.
step() {
  local name="$1"
  shift
  { printf '%s' "$name"; printf '\t%s' "$@"; printf '\n'; } >>"$OUT/steps.tsv"
  echo "==> $name"
  "$@" >"$OUT/$name.txt" 2>&1
  printf '%s\t%s\n' "$name" "$?" >>"$OUT/exit-codes.tsv"
}

P() { uv run python scripts/sign_in_probe.py "$@"; }
API_PID=""
stop_tree() {  # stop a process and everything it started (run.sh starts uv, which starts the API)
  local child
  for child in $(pgrep -P "$1" 2>/dev/null); do stop_tree "$child"; done
  kill "$1" 2>/dev/null
}
finish() {
  [ -n "$API_PID" ] && stop_tree "$API_PID"
  P forget >/dev/null 2>&1
  ./run.sh auth logout >/dev/null 2>&1
}
trap finish EXIT

# ---- 1 Start Keycloak --------------------------------------------------------------------------------------------
step s01-auth-up ./run.sh auth up
step s01-auth-status ./run.sh auth status

# ---- 2 Load the documents ----------------------------------------------------------------------------------------
./run.sh reset >/dev/null 2>&1
./run.sh up >/dev/null 2>&1
step s02-ingest ./run.sh docs ingest
step s02-index ./run.sh docs index
step s02-graph ./run.sh docs graph build

# ---- 3 Sign in on the command line -------------------------------------------------------------------------------
./run.sh auth logout >/dev/null 2>&1
P approve "$OUT/s03-login.txt" santosh &
step s03-login ./run.sh auth login
wait
step s03-whoami ./run.sh auth whoami

# ---- 4 Ask as the signed-in user ---------------------------------------------------------------------------------
step s04-ask ./run.sh docs ask "$RISK"
step s04-stated ./run.sh docs ask "$RISK" --user leo --group legal
step s04-logout ./run.sh auth logout
step s04-after-logout ./run.sh docs ask "$RISK"

# ---- 5 Start the HTTP API ----------------------------------------------------------------------------------------
KG_MEMBERSHIP=live KG_MEMBERSHIP_TTL=0 ./run.sh api >"$WORK/api.log" 2>&1 &
API_PID=$!
for _ in $(seq 1 60); do
  curl -fs "http://127.0.0.1:${KG_API_PORT:-18000}/healthz" >/dev/null 2>&1 && break
  sleep 1
done
step s05-health curl -s "http://127.0.0.1:${KG_API_PORT:-18000}/healthz"
step s05-no-token P raw-ask "" "$RISK"
step s05-bad-token P raw-ask "not-a-token" "$RISK"
step s05-sign-in P token santosh leo ravi dana
step s05-whoami P whoami ravi

# ---- 6 The same question, four users -----------------------------------------------------------------------------
step s06-risk P ask "$RISK" santosh leo ravi dana
step s06-master P ask "$MASTER" santosh dana

# ---- 7 A user is removed from a group mid-session ----------------------------------------------------------------
step s07-remove P group ravi remove /risk
step s07-ask P ask "$RISK" ravi
step s07-add P group ravi add /risk
step s07-ask-again P ask "$RISK" ravi

# ---- 8 The source changes a document's rights --------------------------------------------------------------------
cp -R data/docint/corpus "$WORK/corpus"
uv run python - "$WORK/corpus/manifest.json" <<'PY'
import json, sys
path = sys.argv[1]
data = json.load(open(path, encoding="utf-8"))
for doc in data["documents"]:
    if doc["key"] == "VENDOR-RISKS":
        doc["acl"] = [*doc["acl"], "group:legal"]
open(path, "w", encoding="utf-8").write(json.dumps(data, indent=2) + "\n")
PY
step s08-dry-run ./run.sh docs acl-refresh "$WORK/corpus" --dry-run
step s08-refresh ./run.sh docs acl-refresh "$WORK/corpus" --by "the sign-in walkthrough"
step s08-ask P ask "$RISK" leo
step s08-restore ./run.sh docs acl-refresh data/docint/corpus --by "the sign-in walkthrough"
step s08-ask-again P ask "$RISK" leo

# ---- 9 The audit trail -------------------------------------------------------------------------------------------
step s09-audit-ask ./run.sh docs audit --action ask
step s09-audit-denied ./run.sh docs audit --action access_denied
step s09-audit-acl ./run.sh docs audit --action acl_change

# ---- 10 Sign out, stop the API, put Neo4j back ---------------------------------------------------------------------
stop_tree "$API_PID"
wait "$API_PID" 2>/dev/null
API_PID=""
step s10-forget P forget

uv run python scripts/sync_sign_in.py

echo "==> restoring the one-PDF state of Neo4j"
./run.sh reset >/dev/null 2>&1
./run.sh up >/dev/null 2>&1
./run.sh docs ingest examples/one-pdf/input >/dev/null 2>&1
./run.sh docs index >/dev/null 2>&1
./run.sh docs graph build >/dev/null 2>&1
docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain \
  <examples/one-pdf/queries/counts.cypher >"$WORK/one-pdf-counts.txt" 2>&1
if diff -q "$WORK/one-pdf-counts.txt" examples/one-pdf/output/s13-counts-again.txt >/dev/null; then
  echo "Neo4j is back in the one-PDF state"
else
  echo "WARNING: Neo4j counts differ from the one-PDF state; run ./scripts/capture_one_pdf.sh" >&2
fi
