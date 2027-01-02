#!/usr/bin/env bash
# Run Docker Compose for the MediAssist databases, for example:
#   ./scripts/db.sh ps            show what is running
#   ./scripts/db.sh stop          stop both and keep the data
#   ./scripts/db.sh stop redis    stop only Redis
set -euo pipefail
cd "$(dirname "$0")/.."
# The project name is given here because older Compose versions reject it in the file.
exec docker compose -p mediassist -f infra/docker-compose.yml "$@"
