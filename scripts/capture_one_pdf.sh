#!/usr/bin/env bash
# Run the whole journey of ONE PDF, from the file to a cited answer and its removal (docs/one-pdf-journey.md), and save
# everything the page shows:
#   - the real output of every step, in examples/one-pdf/output/ (NAME.txt), and the command of each in steps.tsv
#   - the four pages of the PDF side by side, and Neo4j Browser screenshots of the live graph, in docs/images/one-pdf/
#     (screenshots need Google Chrome and Playwright, which `uv run --with` installs on demand; a failed screenshot is
#     a warning, not a stop)
# Then it copies the outputs into the document (scripts/sync_one_pdf.py). A test keeps the document identical to the
# saved files, so it cannot drift from the code.
#
# It deletes the demo data first (./run.sh reset) and leaves Neo4j running with this one PDF loaded (the last stage
# deletes it and loads it back), so run
# ./run.sh reset && ./run.sh up && ./run.sh demo afterwards if you want the normal demo state back.
set -uo pipefail
export KG_MODELS="${KG_MODELS:-offline}"  # the saved outputs must be the same on every machine
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export KG_USER="${KG_USER:-analyst}" KG_GROUPS="${KG_GROUPS:-procurement,legal,risk,finance}"  # who is asking
OUT="$ROOT/examples/one-pdf/output"
IN=examples/one-pdf/input
PDF=$IN/vendor-review.pdf
Q=examples/one-pdf/queries
G=examples/one-pdf/gold
UP=examples/one-pdf/update
rm -rf "$OUT"
mkdir -p "$OUT"
: >"$OUT/steps.tsv"
: >"$OUT/exit-codes.tsv"

# step NAME COMMAND...   saves the arguments to steps.tsv and stdout plus stderr to NAME.txt. A non-zero exit is
# recorded, not fatal.
step() {
  local name="$1"
  shift
  { printf '%s' "$name"; printf '\t%s' "$@"; printf '\n'; } >>"$OUT/steps.tsv"
  echo "==> $name"
  "$@" >"$OUT/$name.raw" 2>&1
  printf '%s\t%s\n' "$name" "$?" >>"$OUT/exit-codes.tsv"
  # KG_USER is a stated name, so every question prints the same one-line note; the guide says it once instead
  grep -v "^note: asking as '" "$OUT/$name.raw" >"$OUT/$name.txt"
  rm -f "$OUT/$name.raw"
}

P() { uv run python scripts/flow_probe.py "$@"; }
cypher() { docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain <"$1"; }

./run.sh reset >/dev/null 2>&1
./run.sh up >/dev/null 2>&1

# ---- 1 Input: the PDF and its content types ------------------------------------------------------------------
step s01-input P describe "$PDF" "$IN/manifest.json"
step s01-pages uv run python scripts/make_one_pdf_pages_image.py

# ---- 2 Scan and intake ----------------------------------------------------------------------------------------
step s02-intake P intake "$PDF"
step s02-acl P acl "$IN"

# ---- 3 Parse: the element inventory and one look at each content type ------------------------------------------
step s03-source P source "$PDF"
step s03-headings P blocks "$PDF" --kinds heading
step s03-text P blocks "$PDF" --kinds paragraph --page 1
step s03-list P blocks "$PDF" --kinds list
step s03-table P blocks "$PDF" --kinds table
step s03-figure P blocks "$PDF" --page 2
step s03-columns P blocks "$PDF" --page 3
step s03-ocr P ocr "$PDF" --page 4
step s03-links P links "$PDF"
step s03-furniture P blocks "$PDF" --kinds header,footer

# ---- 4 Chunk, and the first write to Neo4j --------------------------------------------------------------------
step s04-ingest ./run.sh docs ingest "$IN"
step s04-chunks ./run.sh docs show --doc VENDOR-REVIEW@1
step s04-chunk-list cypher "$Q/chunks.cypher"
step s04-sections cypher "$Q/sections.cypher"

# ---- 5 Embed: the vector index and the full-text index -----------------------------------------------------------
step s05-index ./run.sh docs index
step s05-indexes cypher "$Q/indexes.cypher"
step s05-embedding cypher "$Q/embedding.cypher"

# ---- 6 Extract entities and relations ------------------------------------------------------------------------
step s06-build ./run.sh docs graph build
step s06-entities cypher "$Q/entities.cypher"
step s06-relations cypher "$Q/relations.cypher"

# ---- 7 Resolve: one name written two ways, and the communities ------------------------------------------------
step s07-entity ./run.sh docs graph show --name "Orion Limited"
step s07-sameas cypher "$Q/same-as.cypher"
step s07-review ./run.sh docs graph review
step s07-communities cypher "$Q/communities.cypher"

# ---- 8 Load: the schema, the counts and the integrity rules ---------------------------------------------------
step s08-constraints cypher "$Q/schema-constraints.cypher"
step s08-indexes cypher "$Q/schema-indexes.cypher"
step s08-properties cypher "$Q/schema-properties.cypher"
step s08-counts cypher "$Q/counts.cypher"
step s08-relationships cypher "$Q/relationships.cypher"
step s08-document cypher "$Q/document.cypher"
step s08-check ./run.sh docs check
step s08-graph-check ./run.sh docs graph check

# where each content type ended up in the graph
step s08-trace-paragraph cypher "$Q/trace-paragraph.cypher"
step s08-trace-list cypher "$Q/trace-list.cypher"
step s08-trace-table cypher "$Q/trace-table.cypher"
step s08-trace-figure cypher "$Q/trace-figure.cypher"
step s08-trace-caption cypher "$Q/trace-caption.cypher"
step s08-trace-footnote-text cypher "$Q/trace-footnote-text.cypher"
step s08-trace-footnote cypher "$Q/trace-footnote.cypher"
step s08-trace-columns-text cypher "$Q/trace-columns-text.cypher"
step s08-trace-columns cypher "$Q/trace-columns.cypher"
step s08-trace-scan cypher "$Q/trace-scan.cypher"
step s08-trace-equation cypher "$Q/trace-equation.cypher"

# ---- 10 Retrieve: keyword, vector, hybrid, re-rank and the graph walk ----------------------------------------------
step s10-keyword cypher "$Q/keyword.cypher"
step s10-vector cypher "$Q/retrieval-vector.cypher"
step s10-search-keyword ./run.sh docs search "approval limit for orders" --mode keyword --limit 3
step s10-search-vector ./run.sh docs search "approval limit for orders" --mode vector --limit 3
step s10-search-hybrid ./run.sh docs search "approval limit for orders" --mode hybrid --limit 3
step s10-search-rerank ./run.sh docs search "approval limit for orders" --mode rerank --limit 3
step s10-expansion cypher "$Q/retrieval-expansion.cypher"

# ---- 11 Answer with citations ----------------------------------------------------------------------------------
step s11-ask-fact ./run.sh docs ask "What does the vendor risk review cover?"
step s11-ask-linked ./run.sh docs ask "Who supplies Sensor-Y?"
step s11-ask-counting ./run.sh docs ask "How many organizations are in the documents?"
step s11-ask-sheet ./run.sh docs ask "What is the spend of Globex?"
step s11-ask-big ./run.sh docs ask "Give an overview across all documents"
step s11-ask-scan ./run.sh docs ask "How many days before expiry must renewal notice be given?"
step s11-ask-decline ./run.sh docs ask "What is the capital of France?"
step s11-ask-missed ./run.sh docs ask "What is the notice period?"
step s11-cite uv run python scripts/one_pdf_probe.py cite "Who supplies Sensor-Y?"
step s11-by-type uv run python scripts/one_pdf_probe.py by-type "$G/content-types.json"

# ---- 12 Evaluate -----------------------------------------------------------------------------------------------
step s12-entity-eval ./run.sh docs graph eval "$G/entities.json"
step s12-search-eval ./run.sh docs search-eval "$G/search.json"
step s12-ask-eval ./run.sh docs ask-eval "$G/answers.json"
step s12-quality ./run.sh docs quality "$G/answers.json"
step s12-canary ./run.sh docs canary "$G/answers.json"
step s12-metrics ./run.sh docs metrics

# ---- 9 Present: what each Neo4j Browser view draws, counted from the same query -------------------------------------
step view-counts-whole-graph uv run python scripts/view_counts.py "$Q/view-whole-graph.cypher"
step view-counts-schema uv run python scripts/view_counts.py "$Q/view-schema.cypher"
step view-counts-embedded uv run python scripts/view_counts.py "$Q/view-embedded.cypher"
step view-counts-lexical uv run python scripts/view_counts.py "$Q/view-lexical.cypher"
step view-counts-entities-in-chunks uv run python scripts/view_counts.py "$Q/view-entities-in-chunks.cypher"
step view-counts-entity-network uv run python scripts/view_counts.py "$Q/view-entity-network.cypher"
step view-counts-same-as uv run python scripts/view_counts.py "$Q/view-same-as.cypher"
step view-counts-communities uv run python scripts/view_counts.py "$Q/view-communities.cypher"
step view-counts-keyword uv run python scripts/view_counts.py "$Q/view-keyword.cypher"
step view-counts-vector uv run python scripts/view_counts.py "$Q/view-vector.cypher"
step view-counts-expansion uv run python scripts/view_counts.py "$Q/view-expansion.cypher"
step view-counts-citation-path uv run python scripts/view_counts.py "$Q/view-citation-path.cypher"

# ---- 9 Present: Neo4j Browser screenshots of the live graph (before the update below adds a second version) ---------
echo "==> neo4j browser screenshots"
uv run --with playwright --with pillow python scripts/capture_one_pdf_browser.py ||
  echo "warning: could not capture the screenshots; the committed ones were left in place" >&2

# ---- 13 Re-run, update, remove ---------------------------------------------------------------------------------
step s13-reingest-same ./run.sh docs reingest "$IN" --dry-run
step s13-reingest-dry ./run.sh docs reingest "$UP" --dry-run
step s13-reingest ./run.sh docs reingest "$UP"
step s13-index ./run.sh docs index
step s13-graph ./run.sh docs graph build
step s13-versions ./run.sh docs show
step s13-counts-two cypher "$Q/counts.cypher"
step view-counts-versions-two uv run python scripts/view_counts.py "$Q/view-versions.cypher"
uv run --with playwright --with pillow python scripts/capture_one_pdf_browser.py --only one-pdf-versions-two ||
  echo "warning: could not capture the version 2 view" >&2
step s13-ask-versions ./run.sh docs ask "How many days written notice may either party give to end the agreement?"
step s13-ask-as-of ./run.sh docs ask "How many days written notice may either party give to end the agreement?" --as-of 2026-11-15
step s13-delete-v2 ./run.sh docs delete VENDOR-REVIEW@2
step s13-counts-one cypher "$Q/counts.cypher"
step view-counts-versions-one uv run python scripts/view_counts.py "$Q/view-versions.cypher"
uv run --with playwright --with pillow python scripts/capture_one_pdf_browser.py --only one-pdf-versions-one ||
  echo "warning: could not capture the version 1 view" >&2
step s13-delete-v1 ./run.sh docs delete VENDOR-REVIEW@1
step s13-counts-none cypher "$Q/counts.cypher"
step s13-audit ./run.sh docs audit --action delete
step s13-rerun ./run.sh docs reingest "$IN"
step s13-rerun-index ./run.sh docs index
step s13-rerun-graph ./run.sh docs graph build
step s13-counts-again cypher "$Q/counts.cypher"

uv run python scripts/sync_one_pdf.py
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
