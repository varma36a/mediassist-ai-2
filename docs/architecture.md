# Architecture

Everything runs on one laptop, with no cloud account and no API bill.

## Target system

```mermaid
flowchart TD
    UI[Angular app] -->|JWT| API[FastAPI routes]
    subgraph BACKEND[Python backend, one application]
        API --> CLINIC[clinic module: patients, permissions, approvals]
        API --> HARNESS[ai module: harness]
        HARNESS --> CTX[Context engine and RAG]
        HARNESS --> AGENT[LangGraph workflow]
        CTX -->|user identity| CLINIC
        AGENT --> MCP[MCP tools]
        MCP -->|user identity| CLINIC
    end
    CLINIC --> DB[(MongoDB)]
    CTX --> VEC[(Vector search)]
    HARNESS --> LLM[Ollama: local small model]
    API --> QUEUE[Redis queue]
    QUEUE --> WORKER[Document worker, same codebase]
    WORKER --> VEC
```

Today the routes, a general chatbot, the clinic module (MongoDB), sign-in with JWT, the
context engine and conversation memory (MongoDB and Redis) exist. The rest is the target.

## What replaced what

| Original plan | Now | Reason |
|---|---|---|
| ASP.NET Core API + Python AI service | One Python backend with two modules | One language, one deployment |
| Azure OpenAI | Ollama with `qwen3.5:4b` | Free, local, supports tools and JSON output |
| Azure embedding model | A small embedding model in Ollama, chosen in Phase 4 | Same |
| Azure Service Bus | Redis Streams | Redis is already in the stack |
| Application Insights | OpenTelemetry with a local viewer | Same tracing concepts |
| Azure hosting | Docker Compose; cloud is an optional extra | Nothing to pay for |

## Who owns what

| Concern | Module |
|---|---|
| Patients, appointments, users, approvals | `clinic` |
| "Who is calling?" | `identity` |
| "May this doctor see this patient?" | `clinic` |
| Choosing what the model sees | `ai` (context engineering) |
| Agent runs, retries, checkpoints | `ai` (harness engineering) |
| Embeddings and chunks | `ai`; derived data that can be rebuilt |

## Decisions

1. **One application, two modules.** The `ai` module never queries patient collections. It
   calls `clinic` functions and passes the current user, so permission checks exist once.
   Nothing but discipline and tests stops a shortcut here, because there is no network
   boundary. `test_ai_code_cannot_reach_patient_storage` fails on a forbidden import.
2. **The model never enforces permissions.** A prompt is a request; code is a control.
3. **We talk to the model through the OpenAI-style API.** Ollama supports a subset of it.
   Moving to another server that speaks it should mostly be a settings change, but prompts
   must be re-evaluated for every model.
4. **Ollama runs on the Mac itself, not in Docker.** Docker containers on a Mac cannot use
   the Apple GPU, so the model would be much slower.
5. **Use only models that run locally.** Ollama also offers cloud models; those send
   prompts to a remote server.
6. **Logs use route templates and an allow-list of fields**, so patient identifiers are
   not written.

7. **AI memory is derived data, never a medical record.** It is stored apart, labelled as
   unchecked in the prompt, tied to one user and one patient, and deleted after 30 days.
8. **MongoDB holds the truth and Redis holds a copy.** The app works without Redis, more
   slowly. It does not start without MongoDB when `MEDIASSIST_STORAGE=database`.

9. **A token says who you are, not what you may see.** Role and patient access are read from
   the database on every request, so removing access works at once.
10. **Allergy answers come from the allergy list, not from free text** in visit notes.

## What a small model costs us

A 4B model makes more mistakes than a large one: missed instructions, wrong tool
arguments, weaker reasoning over long text. This makes the project a better exercise,
because context selection, validation, retries and evaluation have to do real work. It also
means output quality here says little about a production system.
