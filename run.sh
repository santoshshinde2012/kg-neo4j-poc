#!/usr/bin/env bash
# Graph plus documents: a local Neo4j proof of concept for appliance-manual questions.
set -euo pipefail
cd "$(dirname "$0")"

# Read .env (plain KEY=value lines) so run.sh and docker compose agree. Variables already set in the shell win.
if [ -f .env ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"; value="${line#*=}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    [ -n "${!key+x}" ] || export "$key=$value"
  done < .env
fi

# One compose project per clone is possible: set COMPOSE_PROJECT_NAME (shell or .env) to a unique name.
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-kg-neo4j-poc}"
export NEO4J_BOLT_PORT="${NEO4J_BOLT_PORT:-17687}"
export NEO4J_TEST_BOLT_PORT="${NEO4J_TEST_BOLT_PORT:-17688}"
export NEO4J_URI="${NEO4J_URI:-bolt://localhost:${NEO4J_BOLT_PORT}}"
export NEO4J_TEST_URI="${NEO4J_TEST_URI:-bolt://localhost:${NEO4J_TEST_BOLT_PORT}}"

die() { echo "error: $*" >&2; exit 1; }
step() { printf '\n==> %s\n' "$*"; }

# Refuse to touch a compose project that another clone (a folder that still exists) already owns.
guard_project() {
  local owner here there
  owner=$(docker ps -a --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME" \
    --format '{{.Label "com.docker.compose.project.working_dir"}}' 2>/dev/null | head -n 1 || true)
  [ -n "$owner" ] || return 0
  here=$(pwd -P)
  there=$(cd "$owner" 2>/dev/null && pwd -P) || return 0  # the other folder is gone: its containers are stale
  [ "$here" = "$there" ] && return 0
  die "compose project '$COMPOSE_PROJECT_NAME' already belongs to $there. To run this clone separately, set COMPOSE_PROJECT_NAME=<unique name> and different ports in .env."
}

preflight() {
  command -v docker >/dev/null || die "docker not found. Install Docker Desktop (or Docker Engine with the compose plugin)."
  docker info >/dev/null 2>&1 || die "the Docker daemon is not running. Start Docker Desktop and retry."
  docker compose version >/dev/null 2>&1 || die "'docker compose' (v2) is not available. Update Docker."
  guard_project
  command -v uv >/dev/null || die "uv not found. Install it from https://docs.astral.sh/uv/ and retry."
  uv sync --quiet
}

port_free_or_ours() {  # $1 port, $2 compose service
  local holder
  holder=$(lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null || true)
  [ -z "$holder" ] && return 0
  docker compose ps --status running --services 2>/dev/null | grep -qx "$2" && return 0
  die "port $1 is already in use (pid $holder). Set NEO4J_BOLT_PORT / NEO4J_TEST_BOLT_PORT to a free port."
}

need_neo4j() {
  docker compose ps --status running --services 2>/dev/null | grep -qx neo4j \
    || die "neo4j is not running. Run ./run.sh up first."
}

kg() { uv run kgpoc "$@"; }

usage() {
  cat <<'U'
usage: ./run.sh <command> [args]

Start and explore
  up                      start Neo4j, wait for the health check, create constraints and indexes
  seed [v1|v2]            build, validate and activate a dataset (default v1)
  demo                    reset the POC data, then run the full walkthrough (questions, a bad release, a good one, rollback)
  ask "<question>"        answer one question; options: --region EU --accessory "Wire rack" --cook-time TEXT
                          --release R0001 --json
  release <action>        build DATASET [--fault KIND] [--switch] | list | active | history | switch ID | rollback | discard ID
  ingest-report [v1|v2]   dry run: what would be published, held for review, or reported unsupported (no Docker)
  offline-demo            the same walkthrough on in-memory adapters (no Docker)

Verify
  check                   ruff lint, ruff format check, mypy --strict
  unit                    unit tests with in-memory fakes (no Docker)
  integration             start the throwaway neo4j-test container, run the integration tests, remove it
  test                    check, unit and integration in one go
  verify                  everything from a clean slate with a PASS/FAIL table (resets the demo data)

Operate
  status                  container health and the release list
  logs                    follow the Neo4j log
  down                    stop the containers and keep the demo volume
  reset                   stop the containers and delete the demo volume and .state/
  help                    this text

Exit status: 0 success, 1 a check or release failed or an error occurred, 2 bad arguments or Neo4j unreachable.
Settings come from .env and the environment (see .env.example).
U
}

# ./run.sh verify: run every stage from a clean slate, keep a log per stage, print a PASS/FAIL table.
VERIFY_NAMES=(); VERIFY_RESULTS=(); VERIFY_SECS=(); VERIFY_DETAILS=(); VERIFY_BLOCKED=""
verify_stage() {  # $1 name, $2 "docker" or "local", rest: command
  local name="$1" kind="$2" log t0 rc detail=""
  shift 2
  log="results/verify/${#VERIFY_NAMES[@]}-$name.log"
  VERIFY_NAMES+=("$name")
  if [ "$kind" = docker ] && [ -n "$VERIFY_BLOCKED" ]; then
    VERIFY_RESULTS+=("SKIP"); VERIFY_SECS+=("0"); VERIFY_DETAILS+=("Neo4j did not start"); return 0
  fi
  printf '  running %-14s ...\n' "$name"
  t0=$SECONDS
  set +e; "$@" >"$log" 2>&1; rc=$?; set -e
  case "$name" in
    check) detail=$(grep -h "no issues found" "$log" | sed 's/Success: no issues found in/mypy strict:/' | head -n 1 || true) ;;
    unit|integration) detail=$(grep -hE "[0-9]+ passed" "$log" | tail -n 1 | tr -d '=' | sed 's/^ *//; s/ *$//' || true) ;;
  esac
  VERIFY_SECS+=("$((SECONDS - t0))")
  if [ "$rc" -eq 0 ]; then
    VERIFY_RESULTS+=("PASS")
  else
    VERIFY_RESULTS+=("FAIL"); detail="exit $rc, log: $log"
    [ "$name" = "reset+up" ] && VERIFY_BLOCKED=1
    echo "  --- last lines of $log" >&2; tail -n 12 "$log" >&2
  fi
  VERIFY_DETAILS+=("$detail")
}

verify_all() {
  local i failed=0 total=0 t0=$SECONDS
  mkdir -p results/verify; rm -f results/verify/*.log
  printf 'Verifying the POC from a clean slate (this resets the demo data)\n'
  verify_stage check local "$0" check
  verify_stage unit local "$0" unit
  verify_stage reset+up docker bash -c '"$0" reset && "$0" up' "$0"
  verify_stage seed docker "$0" seed v1
  verify_stage demo docker "$0" demo
  verify_stage offline-demo local "$0" offline-demo
  verify_stage integration docker "$0" integration
  total=$((SECONDS - t0))
  printf '\n%-16s %-7s %6s  %s\n' stage result time detail
  for i in "${!VERIFY_NAMES[@]}"; do
    printf '%-16s %-7s %5ss  %s\n' "${VERIFY_NAMES[$i]}" "${VERIFY_RESULTS[$i]}" "${VERIFY_SECS[$i]}" "${VERIFY_DETAILS[$i]}"
    [ "${VERIFY_RESULTS[$i]}" = PASS ] || failed=1
  done
  if [ "$failed" -eq 0 ]; then
    printf '%-16s %-7s %5ss  Neo4j is still up with the demo data loaded\n' total PASS "$total"
  else
    printf '%-16s %-7s %5ss  logs are in results/verify/\n' total FAIL "$total"
  fi
  return "$failed"
}

cmd="${1:-}"; shift || true
case "$cmd" in
  up)
    preflight
    port_free_or_ours "$NEO4J_BOLT_PORT" neo4j
    docker compose up -d --wait neo4j \
      || { docker compose logs --tail 40 neo4j >&2; die "neo4j did not become healthy (see the log above)."; }
    kg schema
    echo "Neo4j is up: $NEO4J_URI  (browser: http://localhost:${NEO4J_HTTP_PORT:-17474})"
    ;;
  seed)
    preflight; need_neo4j
    kg seed "${1:-v1}"
    ;;
  demo)
    preflight
    docker compose ps --status running --services 2>/dev/null | grep -qx neo4j || "$0" up
    t0=$SECONDS
    kg demo
    printf '\ndemo finished in %d s. Neo4j is still running: ./run.sh down stops it, ./run.sh reset removes its data.\n' \
      $((SECONDS - t0))
    ;;
  ask)
    [ "$#" -ge 1 ] || { usage >&2; die "ask needs a question, for example: ./run.sh ask \"Which appliances can cook Chicken wings in Convection mode?\""; }
    preflight; need_neo4j
    kg ask "$@"
    ;;
  release)
    [ "$#" -ge 1 ] || { usage >&2; die "release needs an action: build, list, history, active, switch, rollback or discard"; }
    preflight; need_neo4j
    kg release "$@"
    ;;
  ingest-report)
    command -v uv >/dev/null || die "uv not found."
    uv run kgpoc --offline ingest-report "${1:-v1}"
    ;;
  offline-demo)
    command -v uv >/dev/null || die "uv not found."
    uv run kgpoc --offline demo
    ;;
  check)
    mkdir -p results
    { echo "\$ ruff check"; uv run ruff check src tests scripts \
      && echo "\$ ruff format --check" && uv run ruff format --check src tests scripts \
      && echo "\$ mypy (strict)" && uv run mypy; } 2>&1 | tee results/check-output.txt
    exit "${PIPESTATUS[0]}"
    ;;
  unit)
    mkdir -p results
    uv run pytest tests/unit -q "$@" 2>&1 | tee results/unit-output.txt
    exit "${PIPESTATUS[0]}"
    ;;
  integration)
    preflight
    mkdir -p results
    port_free_or_ours "$NEO4J_TEST_BOLT_PORT" neo4j-test
    docker compose --profile test up -d --wait neo4j-test \
      || { docker compose --profile test logs --tail 40 neo4j-test >&2; die "neo4j-test did not become healthy."; }
    set +e
    uv run pytest tests/integration -v "$@" 2>&1 | tee results/integration-output.txt
    rc=${PIPESTATUS[0]}
    set -e
    docker compose --profile test rm -sfv neo4j-test >/dev/null 2>&1 || true
    exit "$rc"
    ;;
  verify)
    mkdir -p results
    command -v uv >/dev/null || die "uv not found. Install it from https://docs.astral.sh/uv/ and retry."
    preflight
    verify_all 2>&1 | tee results/verify-summary.txt
    exit "${PIPESTATUS[0]}"
    ;;
  test)
    "$0" check
    "$0" unit
    "$0" integration "$@"
    ;;
  logs)
    guard_project
    docker compose logs -f neo4j
    ;;
  status)
    command -v docker >/dev/null && docker info >/dev/null 2>&1 || die "the Docker daemon is not running. Start Docker Desktop and retry."
    guard_project
    docker compose ps --status running --services 2>/dev/null | grep -qx neo4j \
      || { usage >&2; die "neo4j is not running. Run ./run.sh up first."; }
    docker compose ps
    preflight
    kg release list
    ;;
  down)
    guard_project
    docker compose --profile test down -t 30
    ;;
  reset)
    guard_project
    docker compose --profile test down -v --remove-orphans
    rm -rf .state
    ;;
  help|-h|--help) usage ;;
  "") usage >&2; exit 2 ;;
  *) usage >&2; echo "error: unknown command '$cmd'" >&2; exit 2 ;;
esac
