#!/usr/bin/env bash
# Run the document flow from docs/flow/ on one real sample (a mixed PDF and a contract) and save everything it shows:
#   - the real output of every step, in examples/flow/output/ (NAME.txt)
#   - Neo4j Browser screenshots of the live graph, in docs/images/flow/ (needs Google Chrome and Playwright, which
#     `uv run --with` installs on demand; a failed screenshot is a warning, not a stop)
# Then it copies the outputs into the guides (scripts/sync_flow.py). A test keeps each guide identical to the saved
# files, so the guides cannot drift from the code.
#
# Each step page in docs/flow/<stage>/ has its own captures (names start with t, for example t1-ppt-out). To capture
# only those that need no database, run:   FLOW_ONLY='^t[123]-' ./scripts/capture_flow.sh
# (FLOW_ONLY is a regular expression on the capture name; the saved outputs of other captures are left in place.)
#
# It deletes the demo data first (./run.sh reset) and leaves Neo4j running with the flow data loaded, so run
# ./run.sh reset && ./run.sh up && ./run.sh demo afterwards if you want the normal demo state back.
set -uo pipefail
export KG_MODELS="${KG_MODELS:-offline}"  # the saved outputs must be the same on every machine
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export KG_USER="${KG_USER:-analyst}" KG_GROUPS="${KG_GROUPS:-procurement,legal,risk,finance}"  # who is asking
OUT="$ROOT/examples/flow/output"
IN=examples/flow/input
Q=examples/flow/queries
TYPES=data/docint/types
ONLY="${FLOW_ONLY:-}"
FEAT=examples/flow/steps/page-features.pdf
if [ -z "$ONLY" ]; then rm -rf "$OUT"; fi
mkdir -p "$OUT"
if [ -z "$ONLY" ]; then : >"$OUT/steps.tsv"; fi

# step NAME COMMAND...   saves the arguments to steps.tsv and stdout plus stderr to NAME.txt. A non-zero exit is
# expected for a few commands (a decline is not a failure, but a gate can be), so it is recorded, not fatal.
step() {
  local name="$1"
  shift
  if [ -n "$ONLY" ] && ! [[ "$name" =~ $ONLY ]]; then return 0; fi
  if [ -n "$ONLY" ]; then
    grep -v "^$name	" "$OUT/steps.tsv" >"$OUT/.steps" || true; mv "$OUT/.steps" "$OUT/steps.tsv"
    grep -v "^$name	" "$OUT/exit-codes.tsv" >"$OUT/.codes" || true; mv "$OUT/.codes" "$OUT/exit-codes.tsv"
  fi
  { printf '%s' "$name"; printf '\t%s' "$@"; printf '\n'; } >>"$OUT/steps.tsv"
  echo "==> $name"
  "$@" >"$OUT/$name.raw" 2>&1
  printf '%s\t%s\n' "$name" "$?" >>"$OUT/exit-codes.tsv"
  # KG_USER is a stated name, so every question prints the same one-line note; the guide says it once instead
  grep -v "^note: asking as '" "$OUT/$name.raw" >"$OUT/$name.txt"
  rm -f "$OUT/$name.raw"
}
if [ -z "$ONLY" ]; then : >"$OUT/exit-codes.tsv"; fi

P() { uv run python scripts/flow_probe.py "$@"; }
cypher() { docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain <"$1"; }
ask() { ./run.sh docs ask "$1"; }
lines() { grep -n "$1" "$2" | head -"${3:-3}"; }

both() { "$@"; }
sources_docx() { P source "$TYPES/supply-agreement.docx"; echo; P legacy; }
sources_data() { P describe "$TYPES/spend-export.csv" "$TYPES/vendor-catalog.json" "$TYPES/vendor-feed.xml"; }
sources_data_out() { P source "$TYPES/spend-export.csv" "$TYPES/vendor-catalog.json" "$TYPES/vendor-feed.xml"; }
sources_md_out() { P source "$IN/acme-supply-agreement-v2.md" "$TYPES/vendor-onboarding.html" "$TYPES/risk-scoring.md"; }
pii_in() { lines "contract owner" "$IN/acme-supply-agreement-v2.md" 1; }
pii_out() {
  ./run.sh docs redact "The contract owner is Santosh Shinde (santosh.shinde@acme.example, +91 98765 43210)."
  echo
  cypher "$Q/pii-chunk.cypher"
}
chunking_out() { ./run.sh docs show --doc VENDOR-RISK-REVIEW@1; }
show_asof() {
  echo "$ ./run.sh docs show --as-of 2026-06-01"
  ./run.sh docs show --as-of 2026-06-01
  echo
  echo "$ ./run.sh docs show --as-of 2026-12-01"
  ./run.sh docs show --as-of 2026-12-01
}
users_out() {
  ./run.sh docs ask "Which vendor carries the highest risk?" --json >"$OUT/.answer.json"
  ID=$(python3 -c "import json,sys; print(json.load(open('$OUT/.answer.json'))['answer_id'])")
  python3 - "$OUT/.answer.json" <<'PY'
import json, sys
a = json.load(open(sys.argv[1]))
keep = {k: a[k] for k in ("answer_id", "question", "rung", "text", "route", "warnings", "elapsed_ms")}
keep["evidence"] = [{k: e[k] for k in ("id", "doc_id", "page", "section", "chunk_id")} for e in a["evidence"]]
print(json.dumps(keep, indent=2))
PY
  echo
  echo "$ ./run.sh docs feedback $ID up"
  ./run.sh docs feedback "$ID" up
  ./run.sh docs ask "What is the penalty for late delivery?" --json >"$OUT/.decline.json"
  ID2=$(python3 -c "import json; print(json.load(open('$OUT/.decline.json'))['answer_id'])")
  echo "$ ./run.sh docs report $ID2 \"the contract should say\""
  ./run.sh docs report "$ID2" "the contract should say"
  rm -f "$OUT/.answer.json" "$OUT/.decline.json"
}
reingest_changed() {
  local tmp
  tmp=$(mktemp -d)
  cp "$IN"/* "$tmp"/
  sed -i.bak 's/90 days written notice/60 days written notice/' "$tmp/acme-supply-agreement-v2.md"
  rm -f "$tmp/acme-supply-agreement-v2.md.bak"
  echo "$ diff $IN/acme-supply-agreement-v2.md <copy with one edit>"
  diff "$IN/acme-supply-agreement-v2.md" "$tmp/acme-supply-agreement-v2.md"
  echo
  echo "$ ./run.sh docs reingest <copy> --dry-run"
  ./run.sh docs reingest "$tmp" --dry-run
  rm -rf "$tmp"
}

step 00-reset ./run.sh reset
step 00-up ./run.sh up

# ---- step pages: the captures of docs/flow/<stage>/NN-<step>.md that no stage page already shows ---------------
# 1 Business sources: one small file per format
step t1-ppt-in P peek "$TYPES/vendor-review.pptx"
step t1-ppt-out P blocks "$TYPES/vendor-review.pptx"
step t1-pdf-in P peek "$IN/vendor-risk-review.pdf"
step t1-pdf-out P blocks "$IN/vendor-risk-review.pdf" --kinds list,table,figure
step t1-docx-in P peek "$TYPES/supply-agreement.docx"
step t1-docx-out P blocks "$TYPES/supply-agreement.docx"
step t1-doc-out P legacy
step t1-xlsx-in P peek "$TYPES/vendor-spend.xlsx"
step t1-xlsx-out P blocks "$TYPES/vendor-spend.xlsx"
step t1-text-out P blocks "$TYPES/notes.txt"
step t1-csv-out P blocks "$TYPES/spend-export.csv"
step t1-json-out P blocks "$TYPES/vendor-catalog.json"
step t1-xml-out P blocks "$TYPES/vendor-feed.xml"
step t1-html-in P describe "$TYPES/vendor-onboarding.html" "$TYPES/risk-scoring.md"
step t1-html-out P blocks "$TYPES/vendor-onboarding.html"
step t1-md-out P blocks "$TYPES/risk-scoring.md"
# 2 Intake: the front door on every format
step t2-types-out P detect "$TYPES/vendor-review.pptx" "$IN/vendor-risk-review.pdf" "$TYPES/supply-agreement.docx" \
  "$TYPES/vendor-spend.xlsx" "$TYPES/notes.txt" "$TYPES/spend-export.csv" "$TYPES/vendor-catalog.json" \
  "$TYPES/vendor-feed.xml" "$TYPES/vendor-onboarding.html" "$IN/acme-supply-agreement-v2.md"
# 3 Content extraction: one PDF page with an equation, a table, a chart picture and form fields
step t3-features-in P peek "$FEAT"
step t3-layout-out P blocks "$FEAT" --kinds heading,paragraph
step t3-equation-out P blocks "$FEAT" --kinds equation,paragraph --page 1
step t3-forms-out P blocks "$FEAT" --kinds form_field
step t3-figure-out P blocks "$FEAT" --kinds figure
step t3-xlsx-figures-out P blocks "$TYPES/vendor-spend.xlsx" --kinds figure
step t3-tables-out P blocks "$FEAT" --kinds table
step t3-scan-in P peek "$IN/vendor-risk-review.pdf"

# ---- 1 Business sources: one box per kind of source -------------------------------------------------------------
step s1-ppt-in P describe "$TYPES/vendor-review.pptx"
step s1-ppt-out P source "$TYPES/vendor-review.pptx"
step s1-pdf-in P describe "$IN/vendor-risk-review.pdf"
step s1-pdf-out P source "$IN/vendor-risk-review.pdf"
step s1-docx-in P describe "$TYPES/supply-agreement.docx"
step s1-docx-out sources_docx
step s1-excel-in P describe "$TYPES/vendor-spend.xlsx"
step s1-excel-out P source "$TYPES/vendor-spend.xlsx"
step s1-text-in P describe "$TYPES/notes.txt"
step s1-text-out P source "$TYPES/notes.txt"
step s1-data-in sources_data
step s1-data-out sources_data_out
step s1-md-in P describe "$IN/acme-supply-agreement-v2.md" "$TYPES/vendor-onboarding.html"
step s1-md-out sources_md_out

# ---- 2 Intake -------------------------------------------------------------------------------------------------
step s2-detect-out P intake-demo --only detect
step s2-malware-out P intake-demo --only malware
step s2-acl-in cat "$IN/manifest.json"
step s2-acl-out P acl "$IN"

# ---- 3 Content extraction -------------------------------------------------------------------------------------
step s3-layout-out P blocks "$IN/vendor-risk-review.pdf" --kinds heading,paragraph,list,header,footer --page 1
step s3-equations-in P describe "$TYPES/risk-scoring.md"
step s3-equations-out P blocks "$TYPES/risk-scoring.md" --kinds equation
step s3-forms-out P blocks "$TYPES/vendor-form.pdf" --kinds form_field
step s3-images-out P source "$TYPES/spend-chart.png"
step s3-charts-out P blocks "$IN/vendor-risk-review.pdf" --kinds figure
step s3-ocr-out P ocr "$IN/vendor-risk-review.pdf"
step s3-tables-out P blocks "$IN/vendor-risk-review.pdf" --kinds table

# ---- 4 Understanding ------------------------------------------------------------------------------------------
step s4-vision-out P vision "$IN/vendor-risk-review.pdf"
step s4-unified-out P unified "$IN"
step s4-ingest ./run.sh docs ingest "$IN"
step s4-chunking-out chunking_out
step t4-chunking-acme ./run.sh docs show --doc ACME-SUPPLY@2
step s4-pii-in pii_in
step s4-pii-out pii_out

# ---- 5 Graph building -----------------------------------------------------------------------------------------
step s5-ontology-out P ontology
step s5-build ./run.sh docs graph build
step s5-entities-out cypher "$Q/entities.cypher"
step s5-relations-out cypher "$Q/relations.cypher"
step s5-sameas-out cypher "$Q/same-as.cypher"
step s5-resolution-out ./run.sh docs graph show --name "ABC Limited"
step t5-orion-out ./run.sh docs graph show --name Orion
step s5-communities-out ./run.sh docs graph communities --full
step s5-communities-cypher cypher "$Q/communities.cypher"

# ---- 6 Knowledge stores ---------------------------------------------------------------------------------------
step s6-counts-out cypher "$Q/counts.cypher"
step s6-index ./run.sh docs index
step s6-indexes-out cypher "$Q/indexes.cypher"
step s6-vector-cypher cypher "$Q/vector-index.cypher"
step s6-vector-search ./run.sh docs search "notice period" --mode vector --limit 3
step t6-vector-miss ./run.sh docs search "terminate the agreement" --mode vector --limit 3
step s6-provenance-cypher cypher "$Q/provenance.cypher"
step s6-documents-cypher cypher "$Q/documents.cypher"
step s6-asof show_asof
step s6-chunks-cypher cypher "$Q/chunks.cypher"
step s6-keyword-cypher cypher "$Q/keyword.cypher"
step s6-keyword-search ./run.sh docs search "notice period" --mode keyword --limit 3
step t6-keyword-code ./run.sh docs search "Widget-X" --mode keyword --limit 3
# What each Neo4j Browser view draws, counted from the same query (the guides show it beside the picture)
step view-counts-lexical uv run python scripts/view_counts.py "$Q/view-lexical.cypher"
step view-counts-chunks uv run python scripts/view_counts.py "$Q/view-chunks.cypher"
step view-counts-schema uv run python scripts/view_counts.py "$Q/view-schema.cypher"
step view-counts-entity-graph uv run python scripts/view_counts.py "$Q/view-entity-graph.cypher"
step view-counts-resolution uv run python scripts/view_counts.py "$Q/view-resolution.cypher"
step view-counts-communities uv run python scripts/view_counts.py "$Q/view-communities.cypher"
step view-counts-knowledge-graph uv run python scripts/view_counts.py "$Q/view-knowledge-graph.cypher"
step view-counts-vector uv run python scripts/view_counts.py "$Q/view-vector.cypher"
step view-counts-provenance uv run python scripts/view_counts.py "$Q/view-provenance.cypher"
step view-counts-keyword uv run python scripts/view_counts.py "$Q/view-keyword.cypher"
step view-counts-hybrid uv run python scripts/view_counts.py "$Q/view-hybrid.cypher"
step view-counts-citation uv run python scripts/view_counts.py "$Q/view-citation.cypher"
step view-counts-monitoring uv run python scripts/view_counts.py "$Q/view-monitoring.cypher"
if [ -z "$ONLY" ]; then
  echo "==> neo4j browser screenshots"
  uv run --with playwright --with pillow python scripts/capture_flow_browser.py ||
    echo "warning: could not capture the screenshots; the committed ones were left in place" >&2
fi

# ---- 7 Use and operate ----------------------------------------------------------------------------------------
step s7-hybrid-out ./run.sh docs search "notice period" --mode hybrid --limit 3
step t7-hybrid-widget ./run.sh docs search "Widget-X price" --mode hybrid --limit 3
step s7-ask-answer ask "Which vendor carries the highest risk?"
step s7-ask-table ask "What is the unit price of Widget-X?"
step s7-ask-scan ask "How many days notice for renewal in the addendum?"
step s7-ask-orion ask "What is Orion's risk level?"
step s7-ask-warning ask "Which vendors carry high risk?"
step s7-ask-partial ask "What are the unit price of Widget-X and the payment terms?"
step s7-ask-decline ask "What is the penalty for late delivery?"
step s7-ask-whole ask "Summarize the main themes across all documents"
step s7-users-out users_out
step s7-metrics ./run.sh docs metrics
step s7-gaps ./run.sh docs gaps
step s7-reingest-same ./run.sh docs reingest "$IN" --dry-run
step s7-reingest-changed reingest_changed

# The figures are drawn by code; refresh them, then the guides.
uv run python scripts/render_diagrams.py >/dev/null
uv run python scripts/sync_flow.py
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
