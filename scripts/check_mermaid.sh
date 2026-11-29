#!/usr/bin/env bash
# Validate every ```mermaid block in the README and docs by rendering it with mermaid-cli.
#
#   scripts/check_mermaid.sh            # needs Node.js and Google Chrome; installs mermaid-cli in a temp folder
#   MMDC=/path/to/mmdc scripts/check_mermaid.sh
#
# GitHub draws Mermaid with its own copy of the library; mermaid-cli 11 accepts the same syntax.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

MMDC="${MMDC:-}"
if [[ -z "$MMDC" ]]; then
  command -v npm >/dev/null || { echo "npm is required (install Node.js)" >&2; exit 2; }
  (cd "$WORK" && PUPPETEER_SKIP_DOWNLOAD=1 npm install --silent --no-audit --no-fund @mermaid-js/mermaid-cli@11 >/dev/null)
  MMDC="$WORK/node_modules/.bin/mmdc"
fi

CHROME="${CHROME:-}"
for candidate in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$(command -v google-chrome || true)" "$(command -v chromium || true)"; do
  if [[ -z "$CHROME" && -n "$candidate" && -x "$candidate" ]]; then CHROME="$candidate"; fi
done
[[ -n "$CHROME" ]] || { echo "Google Chrome or Chromium is required (set CHROME=/path)" >&2; exit 2; }
printf '{"executablePath": "%s", "args": ["--no-sandbox"]}\n' "$CHROME" >"$WORK/puppeteer.json"

python3 - "$ROOT" "$WORK" >/dev/null <<'PY'
import re, sys
from pathlib import Path
root, work = Path(sys.argv[1]), Path(sys.argv[2])
docs = [root / "README.md", root / "CONTRIBUTING.md", *sorted((root / "docs").glob("*.md"))]
n = 0
for doc in docs:
    for block in re.findall(r"```mermaid\n(.*?)```", doc.read_text(), re.S):
        n += 1
        (work / f"{n:02d}-{doc.stem}.mmd").write_text(block)
print(n)
PY

status=0
count=0
for f in "$WORK"/*.mmd; do
  [[ -e "$f" ]] || { echo "no Mermaid blocks to check (the docs use code-made figures)"; exit 0; }
  count=$((count + 1))
  if "$MMDC" -q -p "$WORK/puppeteer.json" -i "$f" -o "${f%.mmd}.svg" >"$WORK/out.log" 2>&1; then
    echo "ok    $(basename "$f")"
  else
    echo "FAIL  $(basename "$f")"; cat "$WORK/out.log"; status=1
  fi
done
echo "$count Mermaid block(s) checked"
exit $status
