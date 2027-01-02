#!/usr/bin/env bash
# Start MediAssist AI. Safe to run again: it keeps your .env, model and database.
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

if [ "$(setting MEDIASSIST_STORAGE memory)" = "database" ]; then
  docker info >/dev/null 2>&1 || fail "Docker is not running. Run: open -a Docker
To run without it (memory is lost on restart): MEDIASSIST_STORAGE=memory ./scripts/run.sh"
  echo "Starting MongoDB and Redis. The first time downloads them."
  docker compose -f ../infra/docker-compose.yml up -d --wait
  uv run python -m app.clinic.seed
else
  echo "Running without databases: conversations are lost when the app stops."
fi

model="$(setting MEDIASSIST_LLM_MODEL qwen3.5:4b)"
if ! ollama show "$model" >/dev/null 2>&1; then
  echo "Downloading $model. The first time takes a while."
  ollama pull "$model"
fi

port="${PORT:-8000}"
echo "Open http://127.0.0.1:$port/docs   (Ctrl+C stops the app)"
exec uv run uvicorn app.main:app --reload --no-access-log --port "$port"
