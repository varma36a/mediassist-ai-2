# Architecture

## Target system

```mermaid
flowchart TD
    UI[Angular app] -->|JWT| API[ASP.NET Core API]
    API --> DB[(MongoDB: patients, appointments, approvals)]
    API -->|user identity and request ID| AI[Python AI service]
    AI --> HARNESS[Harness: limits, retries, approvals, checkpoints]
    HARNESS --> CTX[Context engine]
    HARNESS --> AGENT[LangGraph workflow]
    CTX --> RAG[RAG retrieval]
    RAG --> VEC[(Vector search)]
    AGENT --> MCP[MCP tools]
    MCP -->|same permission checks| API
    HARNESS --> LLM[Model in Microsoft Foundry]
    API --> BUS[Azure Service Bus]
    BUS --> WORKER[Python document worker]
    WORKER --> VEC
```

Redis (cache, temporary state), OpenTelemetry and Application Insights support every service.

Only the Python service shell exists today. Everything else is the target.

## Who owns what

| Concern | Owner | Reason |
|---|---|---|
| Patients, appointments, users | .NET API | One source of truth |
| "May this doctor see this patient?" | .NET API | One place to enforce and audit it |
| Approval of clinical drafts | .NET API | It is a legal record, not AI state |
| Choosing what the model sees | AI service | Context engineering |
| Agent runs, retries, checkpoints | AI service | Harness engineering |
| Embeddings and chunks | AI service | Derived data that can be rebuilt |

## Decisions

1. **The AI service does not read patient records from MongoDB directly.** It asks the
   .NET API. Otherwise the permission rules would exist twice and drift apart.
2. **The model never enforces permissions.** A prompt is a request; code is a control.
3. **The request ID starts at the outermost service and is passed along**, so one search
   finds a request's log lines in every service.
4. **Logs use route templates and an allow-list of fields**, so patient identifiers in
   URLs or log calls are not written.
