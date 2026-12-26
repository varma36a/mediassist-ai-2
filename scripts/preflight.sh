#!/usr/bin/env bash
# Read-only check of the tools MediAssist AI needs. Installs and changes nothing.
set -u

check() { # label, needed-from, command...
  local label="$1" phase="$2"; shift 2
  if command -v "$1" >/dev/null 2>&1; then
    printf 'OK       %-10s %s\n' "$label" "$("$@" 2>&1 | head -n 1)"
  else
    printf 'MISSING  %-10s needed: %s\n' "$label" "$phase"
  fi
}

echo "System: $(uname -sm)"
check git     "now"                 git --version
check uv      "now"                 uv --version
check docker  "Phase 3"             docker --version
check ollama  "now"                 ollama --version
check node    "Phase 5"             node --version

if command -v sysctl >/dev/null 2>&1 && mem=$(sysctl -n hw.memsize 2>/dev/null); then
  echo "INFO     memory: $((mem / 1073741824)) GB"
fi
if command -v ollama >/dev/null 2>&1; then
  if models=$(ollama list 2>/dev/null); then
    echo "INFO     local models:"; echo "$models" | sed 's/^/           /'
  else echo "NOTE     ollama is installed but not running (open the Ollama app)"; fi
fi
if command -v docker >/dev/null 2>&1; then
  if docker info >/dev/null 2>&1; then echo "OK       docker daemon is running"
  else echo "NOTE     docker is installed but not running (start Docker Desktop)"; fi
fi
if command -v lsof >/dev/null 2>&1 && lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "NOTE     port 8000 is in use; run uvicorn with --port 8001"
fi
