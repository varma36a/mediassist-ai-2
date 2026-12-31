#!/usr/bin/env bash
# Start MediAssist AI. Safe to run again: it keeps an existing .env and model.
set -euo pipefail
cd "$(dirname "$0")/../backend"

fail() { echo "STOPPED: $1" >&2; exit 1; }

command -v uv >/dev/null 2>&1 || fail "uv is missing. Run: brew install uv"
command -v ollama >/dev/null 2>&1 || fail "Ollama is missing. Get it from https://ollama.com"
curl -fsS -m 5 http://localhost:11434 >/dev/null 2>&1 \
  || fail "Ollama is not running. Run: open -a Ollama   (or: ollama serve, in another tab)"

[ -f .env ] || { cp .env.example .env; echo "Created backend/.env"; }

model="${MEDIASSIST_LLM_MODEL:-$(sed -n 's/^MEDIASSIST_LLM_MODEL=//p' .env | tail -n 1)}"
model="${model:-qwen3.5:4b}"
if ! ollama show "$model" >/dev/null 2>&1; then
  echo "Downloading $model. The first time takes a while."
  ollama pull "$model"
fi

port="${PORT:-8000}"
echo "Open http://127.0.0.1:$port/docs   (Ctrl+C stops the app)"
exec uv run uvicorn app.main:app --reload --no-access-log --port "$port"
