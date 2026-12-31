# MediAssist AI

A learning project: an assistant platform that helps doctors find patient information,
draft documentation and handle admin work. All patient data is synthetic. The system
never diagnoses, prescribes or makes clinical decisions, and its clinical output is
always a draft for a qualified professional to approve.

**Status:** Phase 2. A doctor can ask about one synthetic patient and get a draft with
sources.
Everything runs on your machine: no cloud account, no API key.

## Run it

Needs [uv](https://docs.astral.sh/uv/) (`brew install uv`) and [Ollama](https://ollama.com).

```bash
open -a Ollama          # start the model server
./scripts/run.sh        # downloads the model once (about 3.4 GB), then starts the app
```

Open <http://127.0.0.1:8000/docs>, expand `POST /api/v1/chat`, choose **Try it out**, then
**Execute**.

To ask about a patient, use `POST /api/v1/patients/{patient_id}/ask` with patient `SYN-0001`
and `x-demo-user` set to `dr-rao`. Use `/context` instead of `/ask` to see what the model
would receive, without calling it.

| Task | Command |
|---|---|
| Check tools | `./scripts/preflight.sh` |
| Run tests (in `backend/`) | `uv run pytest` (expect: 53 passed) |
| Ask from the terminal (in `backend/`) | `uv run python -m app.ai.try_model "What is HbA1c?"` |
| Use another port | `PORT=8001 ./scripts/run.sh` |

If your Mac has 8 GB of memory and struggles, set `MEDIASSIST_LLM_MODEL=qwen3.5:2b` in
`backend/.env` and start again.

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

Lessons are in `docs/lessons/`. Start with `phase-01-day-01.md`.
