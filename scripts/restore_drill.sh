#!/usr/bin/env bash
# Prove that a backup can bring the data back: back up, change the data, restore, and check that the change is gone.
#
# Runs against the demo database (./run.sh up first). It seeds release v1 if there is none, so the demo database is left
# with R0001 active. The backup is a temporary file that is removed at the end. Exit status 0 means the restore worked.
set -euo pipefail
cd "$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
run() { echo "\$ ./run.sh $*"; ./run.sh "$@" 2>&1 | grep -v "^ Container "; }

./run.sh release list 2>/dev/null | grep -q "^R0001" || ./run.sh seed v1 >/dev/null 2>&1
before=$(./run.sh release list 2>/dev/null)
run release list
run backup "$tmp/drill.tar.gz" | sed -E "s|/[^ ]*/drill.tar.gz|<tmp>/drill.tar.gz|"
run seed v2 | tail -n 2
changed=$(./run.sh release list 2>/dev/null)
[ "$changed" != "$before" ] || { echo "drill failed: the change after the backup did not show" >&2; exit 1; }
run release list
run restore "$tmp/drill.tar.gz" --yes | sed -E "s|/[^ ]*/drill.tar.gz|<tmp>/drill.tar.gz|"
after=$(./run.sh release list 2>/dev/null)
run release list
run health
[ "$after" = "$before" ] || { echo "drill failed: the release list after the restore differs from the one before" >&2; exit 1; }
echo "restore drill passed: the data is what it was when the backup was taken"
