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

## Phase 3, part 1: conversation memory

**Completed:** follow-up questions; conversation history in MongoDB with a 30-day expiry;
recent turns in Redis; read and delete endpoints; patients stored in MongoDB; Docker Compose
for both databases; a mode that needs no Docker.

**Files created:** `app/ai/memory/`, `app/clinic/mongo.py`, `app/clinic/seed.py`,
`app/storage.py`, `infra/docker-compose.yml`, two test files, one lesson.

**Tests executed:** 68 passed and 2 skipped by default, on Linux. The Redis test also passed
against a real Redis 7 server (Compose uses Redis 8). MongoDB code was tested with a simulated
MongoDB only; the real-MongoDB test and Docker Compose have not been run yet.

**Known limitations**

- `X-Demo-User` is still not authentication.
- The development databases have no password and listen on this computer only.
- Conversations cannot be listed, only read by ID.
- If Redis fails just after a save to MongoDB, recent turns may be out of date until the
  cache expires, at most 30 minutes after its last use.
- A caller can send two questions at once in one conversation; their order is not guaranteed.

**Concepts learned:** kinds of memory, cache-aside, expiry, authoritative versus derived data.

**Next milestone:** Phase 3, part 2: sign-in with JWT, and earlier consultations.

## Phase 3, part 2: sign-in and earlier visits

**Completed:** sign-in with Argon2 password hashes and signed tokens; doctor and receptionist
roles; `/auth/me`; visit notes found by content; random secrets created on each machine. The
`X-Demo-User` header is gone.

**Files created:** `app/identity/`, `app/api/auth.py`, `tests/test_identity.py`, one lesson.

**Tests executed:** 91 passed and 2 skipped, on Linux, with simulated MongoDB. A running server
was also tested with curl in memory mode, using a stand-in for the model.

**Known limitations**

- No limit on failed sign-in attempts, no sign-out and no token refresh yet (Phase 9).
- All invented users share one development password.
- Visit search matches words, not meaning.
- Tokens travel over plain HTTP on this computer. Deployment needs HTTPS (Phase 12).

**Concepts learned:** authentication versus authorization, hashing versus encryption, signed
tokens, roles versus patient access.

**Next milestone:** Phase 4, RAG.
