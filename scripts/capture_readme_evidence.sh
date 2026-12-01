#!/usr/bin/env bash
# Save command output used by the README snapshots, then redraw the images.
#
# Prerequisites: a seeded demo database (`./run.sh up` then `./run.sh demo`)
# for the ask/release captures, and the already-saved
# results/sample-demo-output.txt plus a test log for the charts.
# This script does not reset the database.
set -euo pipefail
export KG_MODELS="${KG_MODELS:-offline}"  # the saved outputs must be the same on every machine
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
WALK="$ROOT/results/walkthrough"
mkdir -p "$WALK" "$ROOT/docs/images"

copy_ask() {
  local name="$1"
  shift
  ./run.sh ask "$@" >"$WALK/$name"
}

if [[ "${1:-}" != "--images-only" ]]; then
  ./run.sh release list >"$WALK/release-list.txt"
  ./run.sh release active >"$WALK/release-active.txt"
  ./run.sh release history >"$WALK/release-history.txt"
  ./run.sh ingest-report v1 >"$WALK/ingest-report.txt"
  copy_ask ask-which.txt "Which appliances can cook Chicken wings in Convection mode?"
  copy_ask ask-rate-no-context.txt "Which appliances can cook Chicken wings in Convection mode, and at what temperature?"
  copy_ask ask-rate-context.txt "Which appliances can cook Chicken wings in Convection mode, and at what temperature?" --region EU --accessory "Wire rack"
  copy_ask ask-cleaning.txt "What does the Home Oven 600 manual say about cleaning?"
  copy_ask ask-toast-grill.txt "Which appliances can cook Toast in Grill mode, and at what temperature?"
  copy_ask ask-empty.txt "Which appliances can cook Whole chicken in Rotisserie mode?"
  copy_ask ask-ambiguous.txt "Which appliances can cook Chicken in Convection mode?"
fi

uv run python scripts/render_snapshots.py
uv run python scripts/render_diagrams.py
uv run python scripts/render_release_graph.py

if command -v google-chrome >/dev/null 2>&1 || [[ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ]]; then
  uv run python scripts/view_counts.py examples/walkthrough/queries/view-demo-graph.cypher >"$WALK/view-counts-demo-graph.txt"
  uv run --with playwright --with pillow python scripts/capture_walkthrough_browser.py --state demo ||
    echo "Neo4j Browser screenshot skipped (is the demo database up?)"
else
  echo "Chrome not found; skipping Neo4j Browser screenshot"
fi
