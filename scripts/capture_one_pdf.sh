#!/usr/bin/env bash
# Run the whole journey of ONE PDF into a knowledge graph (docs/one-pdf-journey.md) and save everything it shows:
#   - the real output of every step, in examples/one-pdf/output/ (NAME.txt), and the command of each in steps.tsv
#   - the four pages of the PDF side by side, and Neo4j Browser screenshots of the live graph, in docs/images/one-pdf/
#     (screenshots need Google Chrome and Playwright, which `uv run --with` installs on demand; a failed screenshot is
#     a warning, not a stop)
# Then it copies the outputs into the document (scripts/sync_one_pdf.py). A test keeps the document identical to the
# saved files, so it cannot drift from the code.
#
# It deletes the demo data first (./run.sh reset) and leaves Neo4j running with this one PDF loaded, so run
# ./run.sh reset && ./run.sh up && ./run.sh demo afterwards if you want the normal demo state back.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
OUT="$ROOT/examples/one-pdf/output"
IN=examples/one-pdf/input
PDF=$IN/vendor-review.pdf
Q=examples/one-pdf/queries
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
  "$@" >"$OUT/$name.txt" 2>&1
  printf '%s\t%s\n' "$name" "$?" >>"$OUT/exit-codes.tsv"
}

P() { uv run python scripts/flow_probe.py "$@"; }
cypher() { docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain <"$1"; }

./run.sh reset >/dev/null 2>&1
./run.sh up >/dev/null 2>&1

# ---- 1 The PDF ------------------------------------------------------------------------------------------------
step j01-input P describe "$PDF" "$IN/manifest.json"
step j01-pages uv run python scripts/make_one_pdf_pages_image.py

# ---- 2 Scan and intake ----------------------------------------------------------------------------------------
step j02-intake P intake "$PDF"
step j02-acl P acl "$IN"

# ---- 3 Parse: the element inventory and one look at each content type ------------------------------------------
step j03-source P source "$PDF"
step j03-headings P blocks "$PDF" --kinds heading
step j03-text P blocks "$PDF" --kinds paragraph --page 1
step j03-list P blocks "$PDF" --kinds list
step j03-table P blocks "$PDF" --kinds table
step j03-figure P blocks "$PDF" --page 2
step j03-columns P blocks "$PDF" --page 3
step j03-ocr P ocr "$PDF" --page 4
step j03-links P links "$PDF"
step j03-furniture P blocks "$PDF" --kinds header,footer

# ---- 4 Chunk and load the lexical graph -----------------------------------------------------------------------
step j04-ingest ./run.sh docs ingest "$IN"
step j04-chunks ./run.sh docs show --doc VENDOR-REVIEW@1
step j04-sections cypher "$Q/sections.cypher"
step j04-chunk-list cypher "$Q/chunks.cypher"

# ---- 5 Extract, resolve and build the entity graph -----------------------------------------------------------
step j05-build ./run.sh docs graph build
step j05-entities cypher "$Q/entities.cypher"
step j05-relations cypher "$Q/relations.cypher"
step j05-communities cypher "$Q/communities.cypher"

# ---- 6 The finished graph in Neo4j ----------------------------------------------------------------------------
step j06-counts cypher "$Q/counts.cypher"
step j06-relationships cypher "$Q/relationships.cypher"
step j06-document cypher "$Q/document.cypher"

# ---- 7 Index and ask --------------------------------------------------------------------------------------------
step j07-index ./run.sh docs index
step j07-indexes cypher "$Q/indexes.cypher"
step j07-embedding cypher "$Q/embedding.cypher"
step j07-keyword cypher "$Q/keyword.cypher"
step j07-search ./run.sh docs search "renewal notice" --mode hybrid --limit 3
step j07-ask-scan ./run.sh docs ask "How many days before expiry must renewal notice be given?"
step j07-ask-table ./run.sh docs ask "Which vendor carries the highest risk?"

# ---- 8 One trace for each content type ------------------------------------------------------------------------
step j08-paragraph cypher "$Q/trace-paragraph.cypher"
step j08-list cypher "$Q/trace-list.cypher"
step j08-table cypher "$Q/trace-table.cypher"
step j08-figure cypher "$Q/trace-figure.cypher"
step j08-caption cypher "$Q/trace-caption.cypher"
step j08-footnote-text cypher "$Q/trace-footnote-text.cypher"
step j08-footnote cypher "$Q/trace-footnote.cypher"
step j08-columns-text cypher "$Q/trace-columns-text.cypher"
step j08-columns cypher "$Q/trace-columns.cypher"
step j08-scan cypher "$Q/trace-scan.cypher"
step j08-equation cypher "$Q/trace-equation.cypher"

# ---- 9 Present and visualise ----------------------------------------------------------------------------------
echo "==> neo4j browser screenshots"
uv run --with playwright --with pillow python scripts/capture_one_pdf_browser.py ||
  echo "warning: could not capture the screenshots; the committed ones were left in place" >&2

uv run python scripts/sync_one_pdf.py
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
