#!/usr/bin/env bash
# Start MediAssist AI. Safe to run again: it keeps your .env, model and database.
# With --prepare-only it gets everything ready but does not start the app (VS Code uses this).
set -euo pipefail
cd "$(dirname "$0")/../backend"

fail() { echo "STOPPED: $1" >&2; exit 1; }
setting() { # name, default: the environment wins, then .env, then the default
  local from_env="${!1:-}" from_file
  from_file="$(sed -n "s/^$1=//p" .env | tail -n 1)"
  echo "${from_env:-${from_file:-$2}}"
}

command -v uv >/dev/null 2>&1 || fail "uv is missing. Run: brew install uv"
command -v ollama >/dev/null 2>&1 || fail "Ollama is missing. Get it from https://ollama.com"
curl -fsS -m 5 http://localhost:11434 >/dev/null 2>&1 \
  || fail "Ollama is not running. Run: open -a Ollama   (or: ollama serve, in another tab)"

[ -f .env ] || { cp .env.example .env; echo "Created backend/.env"; }

ensure_random() { # name, bytes: writes a random value to .env once, then leaves it alone
  [ -n "$(setting "$1" "")" ] && return
  [ -z "$(tail -c 1 .env)" ] || echo >> .env
  echo "$1=$(openssl rand -hex "$2")" >> .env
  echo "Created $1 in backend/.env"
}
ensure_random MEDIASSIST_JWT_SECRET 32
ensure_random MEDIASSIST_DEMO_PASSWORD 6
chmod 600 .env

uv sync --quiet   # install any new packages before the app needs them

if [ "$(setting MEDIASSIST_STORAGE memory)" = "database" ]; then
  docker info >/dev/null 2>&1 || fail "Docker is not running. Run: open -a Docker
To run without it (memory is lost on restart): MEDIASSIST_STORAGE=memory ./scripts/run.sh"
  echo "Starting MongoDB and Redis. The first time downloads them."
  ../scripts/db.sh up -d
  for service in mongo redis; do
    container="$(../scripts/db.sh ps -q "$service")"
    status="unknown"
    for _ in $(seq 1 60); do
      status="$(docker inspect --format '{{.State.Health.Status}}' "$container" 2>/dev/null || echo unknown)"
      [ "$status" = "healthy" ] && break
      sleep 2
    done
    [ "$status" = "healthy" ] || fail "$service did not become ready. See: ./scripts/db.sh logs $service"
  done
  uv run python -m app.clinic.seed
else
  echo "Running without databases: conversations are lost when the app stops."
fi

model="$(setting MEDIASSIST_LLM_MODEL qwen3.5:4b)"
if ! ollama show "$model" >/dev/null 2>&1; then
  echo "Downloading $model. The first time takes a while."
  ollama pull "$model"
fi

if [ "${1:-}" = "--prepare-only" ]; then echo "Ready."; exit 0; fi

port="${PORT:-8000}"
echo "Sign in as dr-rao, dr-lee or desk-mira. The password is MEDIASSIST_DEMO_PASSWORD in backend/.env"
echo "Open http://127.0.0.1:$port/docs   (Ctrl+C stops the app)"
exec uv run uvicorn app.main:app --reload --no-access-log --port "$port"
