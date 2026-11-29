#!/usr/bin/env bash
# Run the walkthrough in docs/walkthrough.md from a clean database and save the real output of every step to
# examples/walkthrough/output/. The doc embeds those files verbatim and a test checks that it still does.
#
# It deletes the demo data first (./run.sh reset) and leaves Neo4j stopped, so run ./run.sh up and ./run.sh demo
# afterwards if you want the normal demo state back.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
OUT="$ROOT/examples/walkthrough/output"
rm -rf "$OUT"
mkdir -p "$OUT"
: >"$OUT/steps.tsv"

V1=examples/walkthrough/toaster-v1
V2=examples/walkthrough/toaster-v2
Q=examples/walkthrough/queries

# step NAME COMMAND...   saves the arguments to steps.tsv (tab separated) and stdout plus stderr to NAME.txt. A
# non-zero exit is expected in two steps (health before the first release, and the release that fails its gates),
# so it is not fatal.
step() {
  local name="$1"
  shift
  { printf '%s' "$name"; printf '\t%s' "$@"; printf '\n'; } >>"$OUT/steps.tsv"
  echo "==> $name"
  "$@" >"$OUT/$name.txt" 2>&1
  local rc=$?
  printf '%s\t%s\n' "$name" "$rc" >>"$OUT/exit-codes.tsv"
}

# The Cypher steps run a query file through cypher-shell in the Neo4j container. The doc shows the same command.
cypher() {
  docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain <"$1"
}

: >"$OUT/exit-codes.tsv"
step 01-reset ./run.sh reset
step 02-up ./run.sh up
step 03-health-before ./run.sh health
step 04-ingest-report ./run.sh ingest-report "$V1"
step 05-seed ./run.sh seed "$V1"
step 06-health-after ./run.sh health
step 07-release-active ./run.sh release active
step 08-cypher-counts cypher "$Q/nodes-by-label.cypher"
step 09-cypher-facts cypher "$Q/use-instructions.cypher"
step 10-cypher-relationships cypher "$Q/relationships.cypher"
# The graph figure in step 6 is drawn from the same release (R0001 is the toaster release right now).
uv run python scripts/render_release_graph.py --sample >/dev/null
step 11-ask-which ./run.sh ask "Which appliances can cook Bagel in Toast mode?"
step 12-ask-needs-context ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?"
step 13-ask-answered ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
step 14-ask-json ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack" --json
step 15-ask-cleaning ./run.sh ask "What does the Toaster Oven 100 manual say about cleaning?"
step 16-ask-no-evidence ./run.sh ask "Which appliances can cook Waffle in Toast mode?"
step 17-ask-held-row ./run.sh ask "Which appliances can cook Frozen pizza in Bake mode?"
step 18-release-build-bad ./run.sh release build "$V2" --fault stale-temperature:TO-100:200
step 19-release-list-after-bad ./run.sh release list
step 20-release-build-switch ./run.sh release build "$V2" --switch
step 21-ask-after-switch ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
step 22-release-rollback ./run.sh release rollback
step 23-ask-after-rollback ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
step 24-release-list ./run.sh release list
step 25-release-history ./run.sh release history
step 26-release-discard ./run.sh release discard R0002
step 27-status ./run.sh status
step 28-down ./run.sh down
step 29-reset ./run.sh reset
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
