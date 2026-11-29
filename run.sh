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
  up             start Neo4j (waits for the health check) and create constraints and indexes
  seed [v1|v2]   build, validate and activate a dataset (default v1)
  demo           reset the POC data, seed v1, ask the sample questions, run a bad and a good release, roll back
  ask "<question>" [--region EU] [--accessory "Wire rack"] [--cook-time ...] [--release R0001] [--json]
  release <build DATASET [--fault ...] [--switch] | list | active | history | switch ID | rollback | discard ID>
  ingest-report [v1|v2]   dry run: what would be published, held for review, or reported unsupported
  offline-demo   the same demo on in-memory adapters (no Docker)
  check          ruff lint, ruff format check, mypy --strict
  unit           unit tests with in-memory fakes (no Docker)
  integration    start the throwaway neo4j-test container, run integration and end-to-end tests, stop it
  test           check + unit + integration (outputs in results/)
  logs           follow the Neo4j log
  status         container health and release list
  down           stop containers (keeps the demo volume)
  reset          stop containers and delete the demo volume and .state/
U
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
  *) usage; exit 1 ;;
esac
