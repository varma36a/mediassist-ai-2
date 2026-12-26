# MediAssist AI

A learning project: an assistant platform that helps doctors find patient information,
draft documentation and handle admin work. All patient data is synthetic. The system
never diagnoses, prescribes or makes clinical decisions, and its clinical output is
always a draft for a qualified professional to approve.

**Status:** Phase 1, Day 1. The AI service runs; no LLM is connected yet.

## Run the AI service

```bash
./scripts/preflight.sh          # read-only tool check
cd ai-service
uv sync                         # creates .venv and installs the locked versions
cp .env.example .env
uv run pytest                   # expect: 12 passed
uv run uvicorn app.main:app --reload --no-access-log
```

Then open <http://127.0.0.1:8000/docs>.

Keep `--no-access-log`. Uvicorn's own access log prints full URLs with query strings,
which could contain patient identifiers. The app writes a safer log line instead.

## Layout

| Folder | Purpose |
|---|---|
| `ai-service/` | Python FastAPI service: context, RAG, agents, harness |
| `backend/` | ASP.NET Core API: patients, permissions, approvals |
| `frontend/` | Angular app |
| `infra/` | Docker Compose and Azure deployment |
| `data/synthetic/` | Invented patients and reports only |
| `docs/` | Architecture, roadmap, progress, interview questions, lessons |

Start with `docs/lessons/phase-01-day-01.md`.
