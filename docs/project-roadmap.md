# Roadmap

The 12 phases keep their order. The backend and Angular app grow in thin slices, because
the original plan named no phase in which to build them.

| Phase | Topic | App slice built alongside | Change from the original plan |
|---|---|---|---|
| 1 | Environment and LLM fundamentals | FastAPI shell | Local model instead of Azure |
| 2 | Context engineering | Patients, allergies, medications, labs (synthetic) | JSON file first; MongoDB arrives in Phase 3 |
| 3 | Memory engineering | JWT, roles, patient-level access | |
| 4 | RAG | Document upload | Local embeddings and vector search |
| 5 | Advanced context engineering | Angular: sign-in, patient page, chat | |
| 6 | Agents and LangGraph | Appointments | |
| 7 | MCP | MCP tools over the clinic module | |
| 8 | Harness engineering | Approval queue | |
| 9 | Security and guardrails | Audit log | |
| 10 | Evaluation and observability | Dashboard | Local trace viewer |
| 11 | Distributed architecture | Document worker | Redis Streams, not Service Bus |
| 12 | Production deployment | Whole system | Docker Compose; cloud optional |

## Status

Phases 1 and 2 and Phase 3, part 1 (conversation memory) are built. Phase 3, part 2 adds
real sign-in with JWT and finding earlier consultations. In Phase 1, function calling was moved to Phase 6, where tools are
needed, and forcing the *model* to return JSON was moved to Phase 4. Tokens and context
windows are taught in Phase 2.

## Phase 1 milestones

1. **Day 1:** repository, virtual environment, FastAPI shell, local model check (built)
2. **Day 2:** Python and Pydantic through a chat endpoint: validation, async, errors (built)
3. LLM fundamentals: tokens, context window, parameters, hallucination, using your model
4. Chatbot quality: system prompt, few-shot, safety boundary
5. Structured outputs and function calling
6. Failure handling, tests, phase review

## When the other documents appear

Each is created in the phase that gives it real content: `context-engineering` (2),
`rag-architecture` (4), `agent-architecture` (6), `mcp-architecture` (7),
`harness-engineering` (8), `security-design` (9), `evaluation-strategy` (10),
`deployment-guide` (12).
