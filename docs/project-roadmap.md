# Roadmap

The 12 phases run in order. The original plan names no phase in which the .NET API and
Angular app are built, although later phases rely on them. The last column is a proposal
to add them as thin slices. It is not agreed yet.

| Phase | Topic | Proposed .NET / Angular slice |
|---|---|---|
| 1 | Environment and LLM fundamentals | none |
| 2 | Context engineering | .NET: patient, allergy, medication and lab endpoints on synthetic data |
| 3 | Memory engineering | .NET: JWT, roles and patient-level access |
| 4 | RAG | .NET: document upload |
| 5 | Advanced context engineering | Angular: sign-in, patient page, chat with citations |
| 6 | Agents and LangGraph | .NET: appointments |
| 7 | MCP | MCP tools call the .NET API |
| 8 | Harness engineering | .NET + Angular: approval queue |
| 9 | Security and guardrails | Audit log across services |
| 10 | Evaluation and observability | Dashboard |
| 11 | Distributed architecture | Service Bus publisher |
| 12 | Production deployment | All services |

## Phase 1 milestones

1. **Day 1:** repository, virtual environment, FastAPI shell (done)
2. Python and Pydantic for a C# developer: validation, async, error handling
3. LLM fundamentals: tokens, context window, parameters, hallucination
4. Connect to Microsoft Foundry
5. Medical information chatbot: system prompt, few-shot, safety boundary
6. Structured outputs and function calling
7. Failure handling, tests, phase review

## When the other documents appear

Each is created in the phase that gives it real content: `context-engineering` (2),
`rag-architecture` (4), `agent-architecture` (6), `mcp-architecture` (7),
`harness-engineering` (8), `security-design` (9), `evaluation-strategy` (10),
`deployment-guide` (12).
