# Phase 1, Day 1: the service shell

Today you build the empty house the AI will live in. The web service does not use an
LLM yet, on purpose: when the model misbehaves later, you want to already trust the logs,
config and tests. A separate command lets you check that your local model works.

## A. Concepts

### Context engineering and harness engineering

An LLM is a stateless function: text in, text out. It remembers nothing between calls and
cannot do anything by itself. Two kinds of engineering surround it.

- **Context engineering decides what goes in.** Which allergies, lab results and
  instructions does the model see for *this* question, in what order, from which source?
- **Harness engineering controls what happens around the call.** Who may run it, how many
  steps, what if it times out, which tools may it use, who approves the result?

In .NET terms: context engineering is like building the exact view model a page needs
instead of passing the whole database. The harness is like the ASP.NET Core pipeline plus
Polly plus authorization policies, wrapped around an unreliable remote call.

A quick test for any future bug: if the model *did not know* something, look at the
context. If the system *did* something it should not have, look at the harness.

### Python pieces, mapped to .NET

| Python | .NET equivalent | Difference to remember |
|---|---|---|
| `uv` | `dotnet` CLI + NuGet | Also installs Python itself |
| `pyproject.toml` | `.csproj` | Holds test and lint config too |
| `uv.lock` | `packages.lock.json` | Always commit it |
| `.venv` | Per-project package restore | Without it, packages install globally and projects clash |
| Uvicorn | Kestrel | Speaks ASGI, the async interface between server and app |
| FastAPI | ASP.NET Core Minimal APIs | Generates OpenAPI from type hints |
| Pydantic | DTOs + DataAnnotations + System.Text.Json | Checks types at runtime |
| `Depends(...)` | Constructor injection | Per function; there is no central container |
| `ContextVar` | `AsyncLocal<T>` | Same idea |

Type hints alone are not enforced when Python runs. `x: int = "hello"` executes happily.
Pydantic and FastAPI are what turn hints into real checks at the boundary.

## B. Why is it needed?

Skipping this shell causes predictable trouble: a wrong setting discovered at 2 a.m.
rather than at startup, a doctor's complaint nobody can trace, a stack trace sent to a
browser, or a patient's number sitting in a log file.

## C. Architecture

The whole system is in `docs/architecture.md`. Today's part:

```mermaid
flowchart LR
    C[Caller] --> U[Uvicorn]
    U --> M[Request context middleware]
    M --> R[Router]
    R --> D[Depends: settings]
    D --> E[Endpoint]
    E --> P[Pydantic response model]
    P --> M
    M --> L[JSON log line]
```

## D. Real-world example

A doctor reports: "The summary failed at 10:42." The error message carried a request ID.
Support searches for that ID and finds the matching log lines from the backend and,
later, the document worker, without the logs revealing which patient it was.

## E and F. The code, explained

Files are in `backend/`. Open each one beside this page.

### `app/core/config.py`

- `class Settings(BaseSettings)`: every field is filled from an environment variable, then
  `.env`, then its default. Environment variables win. Compare `IOptions<T>`.
- `env_prefix="MEDIASSIST_"`: `log_level` is read from `MEDIASSIST_LOG_LEVEL`, so another
  tool's `LOG_LEVEL` cannot interfere.
- `Literal["development", ...]`: only these strings are allowed. `prod` stops the app at
  startup. This is `ValidateOnStart()` for free.
- `@lru_cache`: the first call builds the object and later calls return the same one. It
  is effectively a singleton.

### `app/core/logging.py`

- `request_id_var`: a `ContextVar`. A normal global would be shared by all requests that
  are running at once; a `ContextVar` gives each request its own value.
- `ALLOWED_EXTRA_FIELDS`: only named fields are written. A deny-list ("remove
  patient_name") fails as soon as someone invents a new field name.
- `propagate = False`: stops the line being printed again by the root logger.

### `app/core/middleware.py`

- `call_next(request)` is `await next(context)` in `app.Use(...)`.
- `_resolve_request_id`: the incoming header is untrusted input. Without the pattern
  check, a caller could send a huge value or fake log content.
- `except Exception`: logs the details, returns a generic message. The caller gets the
  request ID, not the reason.
- `request.scope.get("route")`: gives `/boom/{patient_id}` rather than `/boom/SYN-0001`.
- `finally: request_id_var.reset(token)`: runs on success and failure, like `finally` in C#.

### `app/api/system.py`

- `APIRouter`: like `MapGroup`.
- `-> LivenessResponse`: FastAPI uses the return type to validate the response and
  document it.
- `Annotated[Settings, Depends(get_settings)]`: "this parameter is a `Settings`; get it by
  calling `get_settings`". The endpoint never creates its own dependency, so tests can
  replace it.
- `/health/live` checks nothing external. If it checked the database, a database outage
  would make the platform restart healthy containers and add to the problem.

### `app/ai/client.py` and `app/ai/try_model.py`

- `AsyncOpenAI(base_url=...)`: the OpenAI library is only an HTTP client here. It points at
  Ollama on your Mac. Think of a typed `HttpClient` with a different `BaseAddress`.
- `api_key="ollama"`: the library insists on a value and a local Ollama ignores it. This is
  not a secret, so rule 15 (no hardcoded keys) is not broken.
- `messages`: the *entire* input to the model. It keeps nothing from the last call. Every
  later feature, including memory and RAG, comes down to choosing what goes in this list.
- `temperature=0`: prefer the most likely next token, so answers vary less.
- `except APITimeoutError` comes before `APIConnectionError` because it is a subclass. As in
  C#, the first matching handler wins.
- `max_retries=0`: hidden library retries would confuse the harness we build in Phase 8.
- `if __name__ == "__main__":` runs only when the file is started as a program.

### `app/main.py`

- `create_app()`: a factory, so each test gets a fresh app.
- `app = create_app()`: the object Uvicorn loads. `app.main:app` means "module `app.main`,
  variable `app`".

## G. Execution flow and dry run

At startup: Uvicorn imports `app.main` → `create_app()` → settings are validated → logging
is configured → middleware and routes are registered → port 8000 opens.

Dry run of `GET /health/live` with the header `X-Request-ID: angular-app-12345`:

| Step | Where | State |
|---|---|---|
| 1 | Uvicorn | Parses HTTP and calls the app |
| 2 | Middleware | 17 allowed characters, so the ID is accepted |
| 3 | Middleware | `request_id_var = "angular-app-12345"`, timer starts |
| 4 | Router | Matches `/health/live` |
| 5 | Endpoint | Returns `LivenessResponse(status="alive")` |
| 6 | FastAPI | Serializes to `{"status":"alive"}`, status 200 |
| 7 | Middleware | Adds the header, writes one log line |
| 8 | Middleware | `finally` resets the variable |

## H. Testing

`uv run pytest` should report **18 passed**.

| Kind | Covered |
|---|---|
| Positive | Liveness; injected settings; valid request ID reused |
| Negative | 404; 405; invalid environment stops startup |
| Edge | Four malformed request IDs replaced; unlisted log field dropped |
| Failure | Endpoint throws: caller sees no details, log has no patient ID |
| Model client | Answer returned; URL missing; model not pulled; blank answer; server down; timeout |

The model tests use `tests/fake_llm.py`, a small local server standing in for Ollama. Unit
tests check *our* code. Whether the model answers well is a separate job: evaluation,
Phase 10.

Then see fail-fast configuration for yourself:

```bash
MEDIASSIST_ENVIRONMENT=prod uv run python -c "import app.main"
```

Expected: a `ValidationError` listing the four allowed values.

## I. Your assignment

Add `GET /health/ready`. Liveness asks "is the process running?" Readiness asks "can it
do useful work?" For us, that means: is a model endpoint configured?

1. Use the existing setting `llm_base_url`.
2. If it is set, return 200 with `{"status": "ready"}`.
3. If it is missing, return 503 with
   `{"status": "not_ready", "missing": ["llm_base_url"]}`.
4. Do not return the URL itself in either case.
5. Write one test for each case.

Hints: `dependency_overrides` in `tests/conftest.py` shows how to inject different
settings. To choose a status code yourself, return a `JSONResponse` or accept a
`response: Response` parameter.

Before coding, predict the answer: if a load balancer calls readiness and gets 503, should
the container be restarted?

## J. Interview preparation

Fifteen questions with answers are in `docs/interview-questions.md`.

## K. Completion checklist

- [ ] The app runs on my Mac and `/docs` opens
- [ ] 18 tests pass on my Mac
- [ ] `try_model` prints an answer from my local model
- [ ] I can explain what `.venv` and `uv.lock` each do
- [ ] I can explain why the request ID is not a global variable
- [ ] I can say which side, context or harness, a given failure belongs to
- [ ] `/health/ready` is done, with two tests
