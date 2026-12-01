#!/usr/bin/env bash
# Run the walkthrough in docs/walkthrough.md from a clean database and save everything it shows:
#   - the real output of every step, in examples/walkthrough/output/
#   - Neo4j Browser screenshots of the live graph, light and dark, in docs/images/walkthrough/browser-*-light|dark.png
#     (needs Google Chrome and
#     Playwright, which `uv run --with` installs on demand; a failed screenshot is a warning, not a stop)
#   - terminal snapshots drawn from the saved output, in docs/images/walkthrough/term-*.svg and .png
#   - the sample graph figure, drawn from the saved Cypher result
#   - the manual page images and the traceability figure, drawn from the manual file and the saved outputs
# Then it copies the outputs into docs/walkthrough.md (scripts/sync_walkthrough.py). A test keeps the page identical
# to the saved files.
#
# It deletes the demo data first (./run.sh reset) and ends with the data deleted and Neo4j stopped, so run ./run.sh up
# and ./run.sh demo afterwards if you want the normal demo state back.
set -uo pipefail
export KG_MODELS="${KG_MODELS:-offline}"  # the saved outputs must be the same on every machine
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

# Neo4j Browser screenshots (docs/images/walkthrough/browser-*-light|dark.png) are taken at the database state they show:
# seeded (R0001 only) and switched (R0003 active, R0001 retired, R0002 failed); after the rollback R0001 is active again
# and the same picture as before the switch would result, so only its counts are saved. They need
# Google Chrome and a network connection the first time uv fetches Playwright and Pillow; if that is not possible the
# committed screenshots stay as they are and a warning is printed.
browser_shots() {
  echo "==> neo4j browser screenshots ($1)"
  uv run --with playwright --with pillow python scripts/capture_walkthrough_browser.py --state "$1" ||
    echo "warning: could not capture the $1 screenshots; the committed ones were left in place" >&2
}

step 01-reset ./run.sh reset
step 02-up ./run.sh up
step 03-health-before ./run.sh health
step 04-ingest-report ./run.sh ingest-report "$V1"
step 05-seed ./run.sh seed "$V1"
step 06-health-after ./run.sh health
step 07-release-active ./run.sh release active
step 08-cypher-counts cypher "$Q/nodes-by-label.cypher"
step 09-cypher-facts cypher "$Q/use-instructions.cypher"
step 09a-cypher-passages cypher "$Q/passages.cypher"
step 09b-cypher-fact-trace cypher "$Q/fact-trace.cypher"
step 10-cypher-relationships cypher "$Q/relationships.cypher"
step 11-cypher-indexes cypher "$Q/show-indexes.cypher"
step 12-cypher-constraints cypher "$Q/show-constraints.cypher"
step 13-cypher-pointer-before cypher "$Q/release-pointer.cypher"
step 14-cypher-search cypher "$Q/fulltext-search.cypher"
# The graph figure in step 6 is drawn from the same release (R0001 is the toaster release right now).
uv run python scripts/render_release_graph.py --sample >/dev/null
step view-counts-full-graph uv run python scripts/view_counts.py "$Q/view-full-graph.cypher"
step view-counts-appliance uv run python scripts/view_counts.py "$Q/view-appliance.cypher"
step view-counts-instruction-evidence uv run python scripts/view_counts.py "$Q/view-instruction-evidence.cypher"
step view-counts-evidence-table uv run python scripts/view_counts.py "$Q/view-evidence-table.cypher"
step view-counts-schema uv run python scripts/view_counts.py "$Q/view-schema.cypher"
step view-counts-search uv run python scripts/view_counts.py "$Q/view-search.cypher"
step view-counts-active-before uv run python scripts/view_counts.py "$Q/view-active.cypher"
browser_shots seeded
step 15-ask-which ./run.sh ask "Which appliances can cook Bagel in Toast mode?"
step 16-ask-needs-context ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?"
step 17-ask-answered ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
step 18-ask-json ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack" --json
step 19-ask-trace ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack" --trace
step 20-ask-cleaning ./run.sh ask "What does the Toaster Oven 100 manual say about cleaning?"
step 21-ask-no-evidence ./run.sh ask "Which appliances can cook Waffle in Toast mode?"
step 22-ask-held-row ./run.sh ask "Which appliances can cook Frozen pizza in Bake mode?"
step 23-release-build-bad ./run.sh release build "$V2" --fault stale-temperature:TO-100:200
step 24-release-list-after-bad ./run.sh release list
step 25-release-build-switch ./run.sh release build "$V2" --switch
step 26-cypher-pointer-after-switch cypher "$Q/release-pointer.cypher"
step view-counts-active-after uv run python scripts/view_counts.py "$Q/view-active.cypher"
step view-counts-releases uv run python scripts/view_counts.py "$Q/view-releases.cypher"
step view-counts-registry uv run python scripts/view_counts.py "$Q/view-registry.cypher"
browser_shots switched
step 27-ask-after-switch ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
step 28-release-rollback ./run.sh release rollback
step 29-cypher-pointer-after-rollback cypher "$Q/release-pointer.cypher"
step view-counts-active-rollback uv run python scripts/view_counts.py "$Q/view-active.cypher"
step 30-ask-after-rollback ./run.sh ask "Which appliances can cook Bagel in Toast mode, and at what temperature?" --region EU --accessory "Wire rack"
step 31-release-list ./run.sh release list
step 32-release-history ./run.sh release history
step 33-release-discard ./run.sh release discard R0002
step 34-status ./run.sh status
step 35-down ./run.sh down
step 36-reset ./run.sh reset
# The terminal images are drawn from the saved output above.
uv run --with pillow python scripts/render_walkthrough_terminals.py
# The manual page images and the traceability figure are drawn from the manual file and the saved output above.
uv run --with pillow python scripts/render_walkthrough_document.py
uv run python scripts/render_diagrams.py >/dev/null
# The page shows the saved files, so refresh the copies in it.
uv run python scripts/sync_walkthrough.py
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
