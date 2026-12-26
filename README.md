# MediAssist AI

A learning project: an assistant platform that helps doctors find patient information,
draft documentation and handle admin work. All patient data is synthetic. The system
never diagnoses, prescribes or makes clinical decisions, and its clinical output is
always a draft for a qualified professional to approve.

**Status:** Phase 1, Day 1. The backend runs, and a small client talks to a local model.
Everything runs on your machine: no cloud account, no API key.

## Run the backend

```bash
./scripts/preflight.sh          # read-only tool check
cd backend
uv sync                         # creates .venv and installs the locked versions
cp .env.example .env
uv run pytest                   # expect: 18 passed
uv run uvicorn app.main:app --reload --no-access-log
```

Then open <http://127.0.0.1:8000/docs>.

## Try the local model

Install [Ollama](https://ollama.com) and start it, then:

```bash
ollama pull qwen3.5:4b          # about 3.4 GB
cd backend
uv run python -m app.ai.try_model "What does an HbA1c test measure?"
```

If your Mac has 8 GB of memory and struggles, pull `qwen3.5:2b` and set
`MEDIASSIST_LLM_MODEL=qwen3.5:2b` in `backend/.env`.

## Note on logs

Keep `--no-access-log`. Uvicorn's own access log prints full URLs with query strings,
which could contain patient identifiers. The app writes a safer log line instead.

## Layout

| Folder | Purpose |
|---|---|
| `backend/` | Python FastAPI app: clinic data and permissions, plus all AI features |
| `frontend/` | Angular app |
| `infra/` | Docker Compose files |
| `data/synthetic/` | Invented patients and reports only |
| `docs/` | Architecture, roadmap, progress, interview questions, lessons |

Start with `docs/lessons/phase-01-day-01.md`.
