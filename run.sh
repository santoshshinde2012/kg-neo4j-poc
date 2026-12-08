#!/usr/bin/env bash
# Graph Plus Documents: cited answers from a Neo4j graph and document passages (a local proof of concept).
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
auth_profiles=(--profile auth-dev --profile auth-prod)
export KEYCLOAK_PORT="${KEYCLOAK_PORT:-18080}"
export KEYCLOAK_TEST_PORT="${KEYCLOAK_TEST_PORT:-18081}"
export KEYCLOAK_PROD_TEST_PORT="${KEYCLOAK_PROD_TEST_PORT:-18082}"
# auth-prod serves HTTPS with a local CA made by ./run.sh auth init; auth-dev stays plain HTTP (development only).
export KEYCLOAK_TLS_DIR="${KEYCLOAK_TLS_DIR:-./.state/keycloak-tls}"
if [ "${KG_AUTH_PROFILE:-dev}" = prod ]; then
  export KG_OIDC_ISSUER="${KG_OIDC_ISSUER:-https://127.0.0.1:${KEYCLOAK_PORT}/realms/kgpoc}"
  export KG_OIDC_CA_FILE="${KG_OIDC_CA_FILE:-${KEYCLOAK_TLS_DIR}/ca.crt}"
else
  export KG_OIDC_ISSUER="${KG_OIDC_ISSUER:-http://127.0.0.1:${KEYCLOAK_PORT}/realms/kgpoc}"
fi
# The image scanner, run in Docker so nothing is installed on the host (./run.sh scan-images). Pinned by digest.
TRIVY_IMAGE="aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36"
SCAN_IGNORE="deploy/scan/trivyignore.yaml"

die() { echo "error: $*" >&2; exit 1; }
# Neo4j is not reachable: the same status (2) that the command line uses when it cannot connect.
unreachable() { echo "error: $*" >&2; exit 2; }
# A command used wrongly: print the usage, then the reason, and exit 2 (the "bad arguments" status).
usage_error() { usage >&2; echo "error: $*" >&2; exit 2; }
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

# Catch a bad .env before docker or Neo4j turn it into a confusing error. Every problem is listed at once.
validate_env() {
  local problems=() v val seen
  if ! [[ "$COMPOSE_PROJECT_NAME" =~ ^[a-z0-9][a-z0-9_-]*$ ]]; then
    problems+=("COMPOSE_PROJECT_NAME='$COMPOSE_PROJECT_NAME' must start with a lowercase letter or digit and use only lowercase letters, digits, - and _")
  fi
  for v in NEO4J_HTTP_PORT NEO4J_BOLT_PORT NEO4J_TEST_HTTP_PORT NEO4J_TEST_BOLT_PORT KEYCLOAK_PORT KEYCLOAK_TEST_PORT KEYCLOAK_PROD_TEST_PORT; do
    val="${!v:-}"
    [ -n "$val" ] || continue
    if ! [[ "$val" =~ ^[0-9]+$ ]] || [ "$val" -lt 1024 ] || [ "$val" -gt 65535 ]; then
      problems+=("$v='$val' must be a port number between 1024 and 65535")
    fi
  done
  seen=$(printf '%s\n' "${NEO4J_HTTP_PORT:-17474}" "${NEO4J_BOLT_PORT:-17687}" "${NEO4J_TEST_HTTP_PORT:-17475}" \
    "${NEO4J_TEST_BOLT_PORT:-17688}" | sort | uniq -d | tr '\n' ' ')
  [ -z "$seen" ] || problems+=("the four Neo4j ports must all differ (repeated: ${seen% })")
  [ "${KEYCLOAK_PORT}" != "${KEYCLOAK_TEST_PORT}" ] || problems+=("KEYCLOAK_PORT and KEYCLOAK_TEST_PORT must differ")
  seen=$(printf '%s\n' "$KEYCLOAK_PORT" "$KEYCLOAK_TEST_PORT" "$KEYCLOAK_PROD_TEST_PORT" | sort | uniq -d | tr '\n' ' ')
  [ -z "$seen" ] || [ "${KEYCLOAK_PORT}" = "${KEYCLOAK_TEST_PORT}" ] \
    || problems+=("KEYCLOAK_PORT, KEYCLOAK_TEST_PORT and KEYCLOAK_PROD_TEST_PORT must all differ (repeated: ${seen% })")
  [[ "${NEO4J_APP_USER:-kgpoc_app}" =~ ^[A-Za-z][A-Za-z0-9_]*$ ]] \
    || problems+=("NEO4J_APP_USER='${NEO4J_APP_USER}' must start with a letter and use only letters, digits and _")
  case "${KG_AUTH_PROFILE:-dev}" in dev|prod) ;; *) problems+=("KG_AUTH_PROFILE='${KG_AUTH_PROFILE}' must be dev or prod") ;; esac
  if [ -n "${NEO4J_PASSWORD+x}" ] && [ "${#NEO4J_PASSWORD}" -lt 8 ]; then
    problems+=("NEO4J_PASSWORD must be at least 8 characters (Neo4j refuses shorter ones)")
  fi
  for v in COMPOSE_PROJECT_NAME NEO4J_PASSWORD NEO4J_URI NEO4J_USER NEO4J_HTTP_PORT NEO4J_BOLT_PORT; do
    val="${!v:-}"
    case "$val" in \"*|\'*) problems+=("$v starts with a quote; .env values are used literally, so remove the quotes") ;; esac
  done
  [ "${#problems[@]}" -eq 0 ] && return 0
  printf 'error: invalid settings in .env or the environment:\n' >&2
  printf '  - %s\n' "${problems[@]}" >&2
  exit 2
}

preflight() {
  validate_env
  command -v docker >/dev/null || die "docker not found. Install Docker Desktop (or Docker Engine with the compose plugin)."
  docker info >/dev/null 2>&1 || die "the Docker daemon is not running. Start Docker Desktop and retry."
  docker compose version >/dev/null 2>&1 || die "'docker compose' (v2) is not available. Update Docker."
  guard_project
  command -v uv >/dev/null || die "uv not found. Install it from https://docs.astral.sh/uv/ and retry."
  uv sync --quiet --locked --inexact || die "uv.lock does not match pyproject.toml. Run 'uv lock' and commit the result."
}

port_free_or_ours() {  # $1 port, $2 compose service, $3 the setting that moves it (optional)
  local holder
  holder=$(lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null || true)
  [ -z "$holder" ] && return 0
  docker compose "${auth_profiles[@]}" ps --status running --services 2>/dev/null | grep -qx "$2" && return 0
  die "port $1 is already in use (pid $holder). Set ${3:-NEO4J_BOLT_PORT / NEO4J_TEST_BOLT_PORT} to a free port."
}

need_neo4j() {
  docker compose ps --status running --services 2>/dev/null | grep -qx neo4j \
    || unreachable "neo4j is not running. Run ./run.sh up first."
}

kg() { uv run --locked kgpoc "$@"; }

# ---- The answering account. ./run.sh ask, docs ask, docs search and api sign in to Neo4j as NEO4J_APP_USER with every
# query in read access mode, and the Neo4j and Keycloak administrator secrets are removed from their environment.
# Neo4j Community has no roles, so the account is not limited inside the database (docs/operations.md, residual risk).
export NEO4J_APP_USER="${NEO4J_APP_USER:-kgpoc_app}"
APP_PASSWORD_FILE=".state/neo4j-app-password"  # made by ./run.sh up when NEO4J_APP_PASSWORD is not set; mode 600

app_password() {
  if [ -n "${NEO4J_APP_PASSWORD:-}" ]; then printf '%s' "$NEO4J_APP_PASSWORD"; return; fi
  if [ ! -s "$APP_PASSWORD_FILE" ]; then
    mkdir -p "$(dirname "$APP_PASSWORD_FILE")"
    (umask 077 && openssl rand -hex 24 >"$APP_PASSWORD_FILE")
  fi
  cat "$APP_PASSWORD_FILE"
}

# Create or replace the answering account in Neo4j's system database (the password never appears in a command line).
ensure_app_account() {
  KGPOC_APP_USER="$NEO4J_APP_USER" KGPOC_APP_PASSWORD="$(app_password)" \
    docker compose exec -T -e KGPOC_APP_USER -e KGPOC_APP_PASSWORD neo4j sh -c \
    'printf "%s" "CREATE OR REPLACE USER $KGPOC_APP_USER SET PLAINTEXT PASSWORD \$pw CHANGE NOT REQUIRED;" |
     cypher-shell -u neo4j -p "$KGPOC_HEALTH_PASSWORD" -d system --param "pw => \"$KGPOC_APP_PASSWORD\""' >/dev/null \
    || die "could not create the Neo4j account $NEO4J_APP_USER for ask and api (./run.sh logs)."
}

kg_app() {  # an answering command: the app account, read access mode, no administrator secret in its environment
  local password
  password="$(app_password)"
  env -u KEYCLOAK_ADMIN_PASSWORD -u KEYCLOAK_DB_PASSWORD -u NEO4J_APP_PASSWORD \
    NEO4J_USER="$NEO4J_APP_USER" NEO4J_PASSWORD="$password" KG_NEO4J_READ_ONLY=1 uv run --locked kgpoc "$@"
}

# ---- Keycloak (sign-in). Secrets live only in .env (gitignored, mode 600) or the shell; nothing prints them.
random_secret() { openssl rand -hex 24; }
auth_profile() { echo "${KG_AUTH_PROFILE:-dev}"; }
auth_service() { echo "keycloak-$(auth_profile)"; }

# Create .env from .env.example when it is missing, and fill each empty secret with a random value.
auth_init() {
  local key changed=0
  if [ ! -f .env ]; then cp .env.example .env; changed=1; fi
  chmod 600 .env
  for key in KEYCLOAK_ADMIN_PASSWORD KG_SYNC_CLIENT_SECRET KEYCLOAK_DB_PASSWORD; do
    if ! grep -qE "^${key}=.+" .env; then
      local value
      value=$(random_secret)
      if grep -qE "^#? *${key}=" .env; then
        sed -i.bak -E "s|^#? *${key}=.*|${key}=${value}|" .env && rm -f .env.bak
      else
        printf '%s=%s\n' "$key" "$value" >>.env
      fi
      export "$key=$value"
      echo "  $key: generated and saved in .env (not shown)"
      changed=1
    fi
  done
  [ "$changed" -eq 1 ] || echo "  .env already has every Keycloak secret (not shown)"
  if [ -f "$KEYCLOAK_TLS_DIR/server.crt" ]; then
    echo "  Keycloak TLS: $KEYCLOAK_TLS_DIR already has a certificate (delete the folder to make a new one)"
  else
    uv run --locked python -m kg_poc.tls "$KEYCLOAK_TLS_DIR" >/dev/null \
      || die "could not make the Keycloak certificate in $KEYCLOAK_TLS_DIR."
    echo "  Keycloak TLS: a local CA and a certificate for 127.0.0.1 in $KEYCLOAK_TLS_DIR (auth-prod serves HTTPS)"
  fi
}

need_auth_secrets() {
  local missing=() key
  for key in KEYCLOAK_ADMIN_PASSWORD KG_SYNC_CLIENT_SECRET; do [ -n "${!key:-}" ] || missing+=("$key"); done
  [ "$(auth_profile)" = prod ] && [ -z "${KEYCLOAK_DB_PASSWORD:-}" ] && missing+=(KEYCLOAK_DB_PASSWORD)
  [ "${#missing[@]}" -eq 0 ] || die "missing secrets: ${missing[*]}. Run ./run.sh auth init (it writes random values to .env)."
  for key in KEYCLOAK_ADMIN_PASSWORD KG_SYNC_CLIENT_SECRET; do
    local val="${!key}"
    [ "${#val}" -ge 16 ] || die "$key must be at least 16 characters. Run ./run.sh auth init or set a longer value."
  done
}

need_keycloak() {
  docker compose "${auth_profiles[@]}" ps --status running --services 2>/dev/null | grep -qx "$(auth_service)" \
    || unreachable "keycloak is not running. Run ./run.sh auth up first."
}

# The container is healthy before its first start has imported the realm: wait until the realm answers.
wait_for_realm() {  # $1 base URL, $2 tries two seconds apart (default 60), $3 a CA file for an https URL
  local i ca=()
  [ -z "${3:-}" ] || ca=(--cacert "$3")
  for i in $(seq 1 "${2:-60}"); do
    curl -fsS ${ca[@]+"${ca[@]}"} -o /dev/null "$1/realms/kgpoc/.well-known/openid-configuration" 2>/dev/null && return 0
    sleep 2
  done
  return 1
}

# A throwaway Keycloak for the integration tests: its own compose project, port and random secrets, removed after.
AUTH_TEST_PROJECT="${COMPOSE_PROJECT_NAME}-authtest"
auth_test_up() {
  KEYCLOAK_ADMIN_PASSWORD="$KEYCLOAK_TEST_ADMIN_PASSWORD" KG_SYNC_CLIENT_SECRET="$KEYCLOAK_TEST_SYNC_SECRET" \
    docker compose -p "$AUTH_TEST_PROJECT" --profile auth-test up -d --wait keycloak-test \
    && wait_for_realm "http://127.0.0.1:${KEYCLOAK_TEST_PORT}"
}
auth_test_down() { docker compose -p "$AUTH_TEST_PROJECT" --profile auth-test down -v >/dev/null 2>&1 || true; }

# A throwaway copy of the auth-prod profile (production mode on PostgreSQL) for the integration tests: its own compose
# project, volumes, port and random secrets, removed after. The demo project's keycloak-prod, keycloak-db and their
# volume are never touched.
AUTH_PROD_TEST_PROJECT="${COMPOSE_PROJECT_NAME}-authprodtest"
AUTH_PROD_TEST_TLS_DIR="./.state/keycloak-prod-test-tls"  # a throwaway CA for the throwaway auth-prod copy
auth_prod_test_env() {
  KEYCLOAK_TLS_DIR="$AUTH_PROD_TEST_TLS_DIR" KEYCLOAK_PORT="$KEYCLOAK_PROD_TEST_PORT" KEYCLOAK_ADMIN_PASSWORD="$KEYCLOAK_PROD_TEST_ADMIN_PASSWORD" \
    KG_SYNC_CLIENT_SECRET="$KEYCLOAK_PROD_TEST_SYNC_SECRET" KEYCLOAK_DB_PASSWORD="$KEYCLOAK_PROD_TEST_DB_PASSWORD" "$@"
}
auth_prod_test_start() {  # makes a throwaway certificate, starts the database and Keycloak; does not wait for the realm
  rm -rf "$AUTH_PROD_TEST_TLS_DIR"
  uv run --locked python -m kg_poc.tls "$AUTH_PROD_TEST_TLS_DIR" >/dev/null || return 1
  auth_prod_test_env docker compose -p "$AUTH_PROD_TEST_PROJECT" --profile auth-prod up -d keycloak-prod
}
auth_prod_test_down() {
  auth_prod_test_env docker compose -p "$AUTH_PROD_TEST_PROJECT" --profile auth-prod down -v >/dev/null 2>&1 || true
  rm -rf "$AUTH_PROD_TEST_TLS_DIR"
}

usage() {
  cat <<'U'
usage: ./run.sh <command> [args]

Start and explore
  up                      start Neo4j, wait for the health check, create constraints and indexes
  seed [v1|v2|FOLDER]     build, validate and activate a dataset (default v1; a folder works too)
  demo                    reset the POC data, then run the full walkthrough (questions, a bad release, a good one, rollback)
  ask "<question>"        answer one question; options: --region EU --accessory "Wire rack" --cook-time TEXT
                          --release R0001 --json --trace
  release <action>        build DATASET|FOLDER [--fault KIND] [--switch] | list | active | history | switch ID | rollback | discard ID
  ingest-report [DATASET] dry run: what would be published, held for review, or reported unsupported (no Docker)
  offline-demo            the same walkthrough on in-memory adapters (no Docker)
  migrate-demo            rebuild the document graph, then move it to ontology docint/2 step by step (LOCATED_IN)
  health [--json]         readiness: server, database, schema, active release (exit 1 if not ready)
  docs <action>           the document corpus: ingest [FOLDER] | show [--as-of DATE] [--doc ID] | check | graph | index |
                          search | search-eval | vector-recall | ocr-quality | answer-baseline | ask | ask-eval |
                          redact | audit | gaps | gap-close | report | feedback | metrics | quality | canary | compare [--accept] | delete DOC_ID | reingest [FOLDER] [--dry-run]
                          [--prune] | acl-refresh [FOLDER] [--dry-run | --check]

Sign-in with Keycloak (optional; see docs/sign-in.md). KG_AUTH_PROFILE=dev (default) or prod picks the setup
  auth init               create .env from .env.example if needed and fill every empty Keycloak secret at random
  auth up                 start Keycloak (dev: development mode; prod: production mode on PostgreSQL) and wait for health
  auth down               stop Keycloak and keep its data
  auth reset              stop Keycloak and delete its data volumes (the realm is imported again on the next up)
  auth status             container health and the issuer URL
  auth logs               follow the Keycloak log
  auth login [--browser]  sign in (device code; --browser: PKCE in this machine's browser); tokens go to the Keychain
  auth whoami [--json]    the signed-in user and groups, from a checked access token
  auth logout             end the Keycloak session and remove the tokens
  api [--host H] [--port P]  the HTTP API on 127.0.0.1:18000: POST /v1/ask, /v1/search, GET /v1/whoami with a bearer token,
                          GET /metrics for a metrics scraper (no token)

Local models (optional; without them the offline fallbacks are used, see KG_MODELS)
  models [install]        install the model libraries (about 1 GB) and download the pinned models (about 190 MB)
  models status           which local models are installed and downloaded
  models test             run the tests that load the real models
  ollama-test             the Ollama writer and KG_PAGE_VLM reader against a real local Ollama (llama3.2:3b about
                          2.0 GB, qwen2.5vl:3b about 3.2 GB, pulled by you); skipped when Ollama or a model is missing

Verify
  check                   ruff lint, ruff format check, mypy --strict
  deps-audit              check every locked package for known vulnerabilities with pip-audit (needs the network)
  scan-images             scan every Compose image with Trivy in Docker; fail on HIGH or CRITICAL with a fix
                          (ignores with reasons in deploy/scan/trivyignore.yaml; needs the network)
  sbom [FILE]             write the software bill of materials of the runtime packages, CycloneDX 1.5 JSON
                          (default results/sbom.cdx.json; no network)
  unit                    unit tests with in-memory fakes (no Docker) and a coverage report with a minimum
  integration             start throwaway neo4j-test, keycloak-test and an auth-prod pair (keycloak-prod on PostgreSQL),
                          run the integration tests, remove them
  test                    check, unit and integration in one go
  verify                  everything from a clean slate with a PASS/FAIL table (resets the demo data)

Operate
  status                  container health and the release list
  logs                    follow the Neo4j log
  down                    stop the containers (Keycloak too) and keep every volume
  reset                   stop the containers and delete the Neo4j demo volume and .state/ (Keycloak data is kept)
  tls-certs [FOLDER]      make a local CA and a localhost certificate for TLS (default .state/tls)
  backup [FILE]           stop Neo4j, save the demo volume to a .tar.gz (default backups/), start Neo4j again
  restore FILE --yes      replace the demo volume with a backup (see docs/operations.md)
  help                    this text

Exit status: 0 success, 1 a check or release failed or an error occurred, 2 bad arguments, invalid settings or
Neo4j unreachable, 3 the estimated cost is over KG_SPEND_CAP (nothing was started).
Settings come from .env and the environment (see .env.example). Logs go to stderr: --log-level or KG_LOG_LEVEL.
Who is asking (docs ask, search and the evaluations): the signed-in user (./run.sh auth login), or in the labeled
stated mode --user NAME and --group NAME, or KG_USER and KG_GROUPS (KG_AUTH picks; see docs/sign-in.md).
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
    unit|integration)
      detail=$(grep -hE "[0-9]+ passed" "$log" | tail -n 1 | tr -d '=' | sed 's/ in [0-9.]*s.*//; s/^ *//; s/ *$//' || true)
      cov=$(grep -hE "^TOTAL" "$log" | tail -n 1 | awk '{print $NF}' || true)
      [ -z "$cov" ] || detail="$detail, coverage $cov" ;;
    health) detail=$(grep -hE "^(ready|NOT ready)" "$log" | tail -n 1 || true) ;;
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

# Every image in docker-compose.yml (all profiles) through Trivy: HIGH and CRITICAL findings that have a fix fail the
# scan unless deploy/scan/trivyignore.yaml lists them with a reason and an expiry. Images are read from the registry by
# their pinned digest; the vulnerability database is cached in a Docker volume. Needs the network.
scan_images() {
  local img images failed=0 rc
  images=$(docker compose --profile test "${auth_profiles[@]}" --profile auth-test --profile observability \
    config --images 2>/dev/null | sort -u)
  [ -n "$images" ] || die "no images found in docker-compose.yml."
  for img in $images; do
    case "$img" in *@sha256:*) ;; *) echo "FAIL  $img is not pinned by digest"; failed=1; continue ;; esac
    printf '\n==> %s\n' "$img"
    rc=0
    docker run --rm --cap-drop ALL --security-opt no-new-privileges \
      -v "${COMPOSE_PROJECT_NAME}_trivy-cache:/root/.cache/trivy" -v "$PWD/$SCAN_IGNORE:/scan/ignore.yaml:ro" \
      "$TRIVY_IMAGE" image --quiet --image-src remote --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed \
      --ignorefile /scan/ignore.yaml --exit-code 1 "$img" || rc=$?
    if [ "$rc" -eq 0 ]; then echo "PASS  $img"; else echo "FAIL  $img"; failed=1; fi
  done
  if [ "$failed" -eq 0 ]; then
    printf '\nscan-images: PASS (no HIGH or CRITICAL finding with a fix, beyond the ones in %s)\n' "$SCAN_IGNORE"
  else
    printf '\nscan-images: FAIL. Update the image digest, or list the finding in %s with a reason and expired_at.\n' \
      "$SCAN_IGNORE"
  fi
  return "$failed"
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
  verify_stage health docker "$0" health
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
    ensure_app_account
    echo "Neo4j is up: $NEO4J_URI  (browser: http://localhost:${NEO4J_HTTP_PORT:-17474}; ask and api use the account $NEO4J_APP_USER)"
    ;;
  seed)
    preflight; need_neo4j
    kg seed "${1:-v1}"
    ;;
  health)
    preflight; need_neo4j
    kg health "$@"
    ;;
  tls-certs)
    uv run --locked python -m kg_poc.tls "$@"
    ;;
  backup)
    preflight
    dest="${1:-backups/neo4j-data-$(date +%Y%m%d-%H%M%S).tar.gz}"
    docker volume inspect "${COMPOSE_PROJECT_NAME}_neo4j-data" >/dev/null 2>&1 || die "there is no demo volume yet. Run ./run.sh up first."
    mkdir -p "$(dirname "$dest")"
    dir=$(cd "$(dirname "$dest")" && pwd -P); base=$(basename "$dest")
    was_running=0
    docker compose ps --status running --services 2>/dev/null | grep -qx neo4j && was_running=1
    step "stopping neo4j for a consistent copy (Community edition has no online backup)"
    docker compose stop -t 60 neo4j
    rc=0
    docker compose run --rm --no-deps -T -v "$dir:/backup" --entrypoint tar neo4j czf "/backup/$base" -C /data . || rc=$?
    if [ "$was_running" -eq 1 ]; then docker compose up -d --wait neo4j || rc=1; fi
    [ "$rc" -eq 0 ] || die "backup failed (exit $rc); Neo4j was restarted if it had been running."
    echo "backup written: $dir/$base ($(du -h "$dir/$base" | cut -f1))"
    ;;
  restore)
    [ "$#" -ge 1 ] || usage_error "restore needs a backup file: ./run.sh restore backups/<file>.tar.gz --yes"
    [ -f "$1" ] || die "backup file not found: $1"
    [ "${2:-}" = "--yes" ] || { echo "error: restore replaces ALL data in the demo volume with $1. Run it again with --yes to confirm." >&2; exit 2; }
    tar tzf "$1" >/dev/null 2>&1 || die "$1 is not a readable .tar.gz backup."
    preflight
    dir=$(cd "$(dirname "$1")" && pwd -P); base=$(basename "$1")
    step "stopping neo4j and replacing the demo volume with $base"
    docker compose stop -t 60 neo4j
    docker compose run --rm --no-deps -T -v "$dir:/backup:ro" --entrypoint sh neo4j \
      -c 'find /data -mindepth 1 -delete && tar xzf "/backup/$0" -C /data' "$base" \
      || die "restore failed; the demo volume may be empty. Run ./run.sh reset and ./run.sh up to start clean."
    "$0" up
    ;;
  demo)
    preflight
    docker compose ps --status running --services 2>/dev/null | grep -qx neo4j || "$0" up
    t0=$SECONDS
    kg demo
    printf '\ndemo finished in %d s. Neo4j is still running: ./run.sh down stops it, ./run.sh reset removes its data.\n' \
      $((SECONDS - t0))
    ;;
  api)
    preflight; need_neo4j; need_keycloak
    kg_app serve "$@"
    ;;
  ask)
    [ "$#" -ge 1 ] || usage_error "ask needs a question, for example: ./run.sh ask \"Which appliances can cook Chicken wings in Convection mode?\""
    preflight; need_neo4j
    kg_app ask "$@"
    ;;
  release)
    [ "$#" -ge 1 ] || usage_error "release needs an action: build, list, history, active, switch, rollback or discard"
    preflight; need_neo4j
    kg release "$@"
    ;;
  docs)
    [ "$#" -ge 1 ] || usage_error "docs needs an action: ingest, show or check"
    preflight; need_neo4j
    case "$1" in ask|search) kg_app docs "$@" ;; *) kg docs "$@" ;; esac
    ;;
  models)
    command -v uv >/dev/null || die "uv not found. Install it from https://docs.astral.sh/uv/ and retry."
    action="${1:-install}"
    case "$action" in
      install)
        echo "Installing the model libraries (PyTorch, sentence-transformers, spaCy: about 1 GB) from uv.lock ..."
        uv sync --locked --inexact --group models || die "could not install the model libraries (see the message above)."
        uv run --locked --group models python -m kg_poc.adapters.docint.local_models fetch \
          || die "the model download failed. Check the network and run ./run.sh models again; it resumes."
        echo "Done. Local models are used when KG_MODELS is auto (the default) or local; set KG_MODELS=offline to turn them off."
        echo "Chunks embedded with another model are re-embedded by './run.sh docs index'."
        ;;
      status) uv run --locked python -m kg_poc.adapters.docint.local_models status ;;
      test)
        shift
        KG_TEST_MODELS=local uv run --locked --group models pytest -m "" -q -p no:cacheprovider \
          tests/unit/test_real_models.py tests/unit/test_golden_set.py tests/unit/test_red_team.py "$@"
        ;;
      *) usage_error "models needs an action: install, status or test" ;;
    esac
    ;;
  ingest-report)
    command -v uv >/dev/null || die "uv not found."
    uv run kgpoc --offline ingest-report "${1:-v1}"
    ;;
  migrate-demo)
    preflight
    docker compose ps --status running --services 2>/dev/null | grep -qx neo4j || "$0" up
    uv run --locked python -m kg_poc.migrate_demo
    ;;
  offline-demo)
    command -v uv >/dev/null || die "uv not found."
    uv run kgpoc --offline demo
    ;;
  check)
    mkdir -p results
    { echo "\$ uv lock --check"; uv lock --check \
      && echo "\$ ruff check" && uv run --locked ruff check src tests scripts \
      && echo "\$ ruff format --check" && uv run --locked ruff format --check src tests scripts \
      && echo "\$ mypy (strict)" && uv run --locked mypy; } 2>&1 | tee results/check-output.txt
    exit "${PIPESTATUS[0]}"
    ;;
  sbom)
    # The runtime packages exactly as uv.lock pins them (versions and hashes), as a CycloneDX 1.5 document.
    command -v uv >/dev/null || die "uv not found."
    out="${1:-results/sbom.cdx.json}"
    mkdir -p "$(dirname "$out")"
    uv export --locked --no-dev --format cyclonedx1.5 --quiet -o "$out" \
      || die "uv.lock does not match pyproject.toml. Run 'uv lock' and commit the result."
    echo "wrote $out (CycloneDX 1.5, runtime packages from uv.lock)"
    ;;
  scan-images)
    command -v docker >/dev/null || die "docker not found."
    [ -f "$SCAN_IGNORE" ] || die "$SCAN_IGNORE is missing."
    mkdir -p results
    scan_images 2>&1 | tee results/scan-images.txt
    exit "${PIPESTATUS[0]}"
    ;;
  deps-audit)
    # Checks every locked package (all groups) against the public advisory databases. Needs the network; pip-audit is
    # pinned so the check itself does not drift.
    command -v uv >/dev/null || die "uv not found."
    mkdir -p results
    uv export --locked --all-groups --no-emit-project --format requirements-txt --quiet -o results/deps-audit-requirements.txt \
      || die "uv.lock does not match pyproject.toml. Run 'uv lock' and commit the result."
    uv tool run pip-audit@2.10.1 --disable-pip --progress-spinner off -r results/deps-audit-requirements.txt 2>&1 \
      | tee results/deps-audit-output.txt
    exit "${PIPESTATUS[0]}"
    ;;
  ollama-test)
    # opt-in: the Ollama writer and the KG_PAGE_VLM reader against a real local Ollama. Nothing is pulled here; a
    # missing model or a stopped Ollama skips its tests with the reason (ollama pull llama3.2:3b qwen2.5vl:3b).
    KG_OLLAMA_IT=1 uv run --locked pytest -m ollama -v -p no:cacheprovider --no-cov tests/integration/test_ollama_real.py "$@"
    ;;
  unit)
    mkdir -p results
    # Coverage (with the minimum from pyproject.toml) applies to a full run; extra pytest arguments skip it.
    if [ "$#" -eq 0 ]; then cov=(--cov --cov-report=term); else cov=(); fi
    uv run --locked pytest tests/unit tests/docs -q "${cov[@]}" "$@" 2>&1 | tee results/unit-output.txt
    exit "${PIPESTATUS[0]}"
    ;;
  integration)
    preflight
    mkdir -p results
    port_free_or_ours "$NEO4J_TEST_BOLT_PORT" neo4j-test
    KEYCLOAK_TEST_ADMIN_PASSWORD=$(random_secret)
    KEYCLOAK_TEST_SYNC_SECRET=$(random_secret)
    export KEYCLOAK_TEST_ADMIN_PASSWORD KEYCLOAK_TEST_SYNC_SECRET
    export KEYCLOAK_TEST_URL="http://127.0.0.1:${KEYCLOAK_TEST_PORT}"
    port_free_or_ours "$KEYCLOAK_PROD_TEST_PORT" keycloak-prod-test-unused KEYCLOAK_PROD_TEST_PORT
    KEYCLOAK_PROD_TEST_ADMIN_PASSWORD=$(random_secret)
    KEYCLOAK_PROD_TEST_SYNC_SECRET=$(random_secret)
    KEYCLOAK_PROD_TEST_DB_PASSWORD=$(random_secret)
    export KEYCLOAK_PROD_TEST_ADMIN_PASSWORD KEYCLOAK_PROD_TEST_SYNC_SECRET KEYCLOAK_PROD_TEST_DB_PASSWORD
    export KEYCLOAK_PROD_TEST_URL="https://127.0.0.1:${KEYCLOAK_PROD_TEST_PORT}" KEYCLOAK_PROD_TEST_PROJECT="$AUTH_PROD_TEST_PROJECT"
    export KEYCLOAK_PROD_TEST_CA="$AUTH_PROD_TEST_TLS_DIR/ca.crt"
    trap 'auth_test_down; auth_prod_test_down' EXIT
    # Production mode builds itself on first start, so it starts first and is waited for after the others.
    auth_prod_test_start || { auth_prod_test_env docker compose -p "$AUTH_PROD_TEST_PROJECT" --profile auth-prod logs --tail 40 >&2; die "keycloak-prod (throwaway) did not start."; }
    auth_test_up || { docker compose -p "$AUTH_TEST_PROJECT" --profile auth-test logs --tail 40 keycloak-test >&2; die "keycloak-test did not become healthy."; }
    docker compose --profile test up -d --wait neo4j-test \
      || { docker compose --profile test logs --tail 40 neo4j-test >&2; die "neo4j-test did not become healthy."; }
    wait_for_realm "$KEYCLOAK_PROD_TEST_URL" 150 "$KEYCLOAK_PROD_TEST_CA" \
      || { auth_prod_test_env docker compose -p "$AUTH_PROD_TEST_PROJECT" --profile auth-prod logs --tail 40 keycloak-prod >&2; die "keycloak-prod (throwaway) did not serve the realm."; }
    set +e
    # Appends to the unit run's coverage data, so the report is the combined unit plus integration coverage.
    uv run --locked pytest tests/integration -v --cov --cov-append --cov-fail-under=0 --cov-report=term "$@" \
      2>&1 | tee results/integration-output.txt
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
      || { usage >&2; unreachable "neo4j is not running. Run ./run.sh up first."; }
    docker compose ps
    preflight
    kg release list
    ;;
  auth)
    action="${1:-}"; shift || true
    case "$action" in
      init) auth_init ;;
      up)
        preflight; need_auth_secrets
        other=$([ "$(auth_profile)" = dev ] && echo keycloak-prod || echo keycloak-dev)
        [ "$other" = keycloak-prod ] && other="keycloak-prod keycloak-db"
        # shellcheck disable=SC2086
        docker compose "${auth_profiles[@]}" stop $other >/dev/null 2>&1 || true
        [ "$(auth_profile)" = dev ] || [ -f "$KEYCLOAK_TLS_DIR/server.crt" ] \
          || die "auth-prod serves HTTPS and needs a certificate in $KEYCLOAK_TLS_DIR. Run ./run.sh auth init first."
        port_free_or_ours "$KEYCLOAK_PORT" "$(auth_service)" KEYCLOAK_PORT
        docker compose --profile "auth-$(auth_profile)" up -d --wait "$(auth_service)" \
          || { docker compose "${auth_profiles[@]}" logs --tail 40 "$(auth_service)" >&2; die "keycloak did not become healthy (see the log above)."; }
        base="${KG_OIDC_ISSUER%/realms/*}"
        wait_for_realm "$base" 60 "${KG_OIDC_CA_FILE:-}" || die "keycloak is up but the kgpoc realm does not answer (./run.sh auth logs)."
        echo "Keycloak ($(auth_profile)) is up: issuer $KG_OIDC_ISSUER  (admin console: $base/admin/)"
        [ "$(auth_profile)" = prod ] || echo "  auth-dev is plain HTTP for development on this machine; KG_AUTH_PROFILE=prod serves HTTPS"
        ;;
      down) guard_project; docker compose "${auth_profiles[@]}" stop -t 30 keycloak-dev keycloak-prod keycloak-db ;;
      reset)
        guard_project
        docker compose "${auth_profiles[@]}" rm -sfv keycloak-dev keycloak-prod keycloak-db >/dev/null 2>&1
        for vol in keycloak-dev-data keycloak-db-data; do
          docker volume rm "${COMPOSE_PROJECT_NAME}_${vol}" >/dev/null 2>&1 || true
        done
        echo "Keycloak containers and data removed; the realm is imported again on the next ./run.sh auth up"
        ;;
      status)
        guard_project; need_keycloak
        docker compose "${auth_profiles[@]}" ps keycloak-dev keycloak-prod keycloak-db
        echo "issuer: $KG_OIDC_ISSUER"
        ;;
      logs) guard_project; docker compose "${auth_profiles[@]}" logs -f "$(auth_service)" ;;
      login|logout|whoami) preflight; need_keycloak; kg auth "$action" "$@" ;;
      "") usage_error "auth needs an action: init, up, down, reset, status, logs, login, logout or whoami" ;;
      *) usage_error "unknown auth action '$action'" ;;
    esac
    ;;
  down)
    guard_project
    docker compose --profile test "${auth_profiles[@]}" down -t 30
    ;;
  reset)
    guard_project
    docker compose --profile test rm -sfv neo4j neo4j-test >/dev/null
    docker volume rm "${COMPOSE_PROJECT_NAME}_neo4j-data" >/dev/null 2>&1 || true
    # the Keycloak certificate of ./run.sh auth init is not Neo4j data: keep it
    [ ! -d .state ] || find .state -mindepth 1 -maxdepth 1 ! -name keycloak-tls -exec rm -rf {} +
    ;;
  help|-h|--help) usage ;;
  "") usage >&2; exit 2 ;;
  *) usage >&2; echo "error: unknown command '$cmd'" >&2; exit 2 ;;
esac
