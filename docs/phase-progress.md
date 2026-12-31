# Phase progress

## Phase 1, Day 1

**Completed:** repository structure; Python 3.13 virtual environment with locked
dependencies; FastAPI service with liveness and info endpoints; typed settings; JSON logs;
request IDs; safe 500 responses; a client and command for the local model.

**Design change:** .NET and Azure were dropped in favour of one Python backend and local
open models. See "What replaced what" in `architecture.md`.

**Tests executed:** 18 passed (pytest) and ruff clean, on Linux with Python 3.13.18. The
server was also started and called with curl. The
model client was tested against a fake server, not a real model. Not yet run on the
developer's Mac.

**Known limitations**

- No authentication. Bind to 127.0.0.1 only.
- FastAPI's own 404, 405 and 422 responses do not use the problem+json shape yet.
- Exception text is written to the logs in full, so code must not put patient data or
  secrets in exception messages. Revisit in Phase 9.
- Uvicorn's startup lines are plain text, not JSON.

**Concepts learned:** virtual environments and lock files, ASGI, app factory, dependency
injection with `Depends`, middleware, `ContextVar`, fail-fast configuration.

**Remaining in Phase 1:** milestones 2 to 6 in the roadmap.

**Next milestone:** Day 2.

## Phase 1, Day 2

**Completed:** `POST /api/v1/chat` with validated input, AI-labelled answers and a 503 when
the model fails; a one-command start script.

**Files created:** `app/api/chat.py`, `tests/test_chat.py`, `scripts/run.sh`, the Day 2 lesson.

**Tests executed:** 29 passed (pytest) and ruff clean, on Linux. The running server was
called with curl for the 200, 422 and 503 cases, using a stand-in for the model. Not yet run
with a real model or on the developer's Mac.

**Known limitations**

- No conversation history: every question stands alone.
- Refusing diagnosis depends only on the system prompt, which is guidance, not a control.
- 422 responses echo the submitted value back to the caller.
- Answers are not streamed, and no limit exists on simultaneous requests.

**Concepts learned:** Pydantic models, `yield` dependencies, exception handlers, testing
around a model.

**Remaining in Phase 1:** milestones 3 to 6 in the roadmap.

**Next milestone:** Phase 2.

## Phase 2: context engineering

**Completed:** synthetic patients with access checks; context builder, manager, token
manager, prompt manager and validator; `/context` preview and `/ask` with sources; citation
checks in code.

**Files created:** `app/clinic/`, `app/ai/context/`, `app/ai/patient_assistant.py`,
`app/api/patients.py`, `app/api/dependencies.py`, `app/api/errors.py`,
`data/synthetic/clinic.json`, two test files, two documents.

**Tests executed:** 53 passed (pytest) and ruff clean, on Linux, using a stand-in for the
model. Answer quality with the real model has not been measured.

**Known limitations**

- `X-Demo-User` is not authentication. It works only in development and test.
- Records come from a JSON file; there is no database yet.
- Section choice uses keywords and misses synonyms.
- A valid citation shows that a source exists, not that the answer matches it.
- Successful patient reads are not audited yet (Phase 9).

**Concepts learned:** selection, priority, budgets, provenance, isolation, missing versus
negative facts, untrusted text.

**Next milestone:** Phase 3, memory, with MongoDB, Redis and real sign-in.
