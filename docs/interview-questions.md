# Interview questions

## Phase 1, Day 1

### Beginner

**1. What does a virtual environment solve?**
Python installs packages per interpreter, so two projects needing different versions of a
library would clash. A virtual environment gives each project its own package folder.

**2. How do FastAPI, Starlette, Uvicorn and Pydantic relate?**
Uvicorn is the server that accepts connections. Starlette provides routing and middleware.
FastAPI builds on Starlette and adds dependency injection and OpenAPI. Pydantic validates
and serializes data.

**3. Are Python type hints enforced at runtime?**
Not by Python. Static checkers read them, and libraries such as Pydantic use them to
validate at runtime.

**4. Why commit the lock file but not `.env`?**
The lock file makes every machine install the same versions. `.env` may hold secrets and
differs per machine. Commit `.env.example` to document the variables.

**5. What is the difference between an LLM and an AI application?**
The LLM maps input text to output text. The application supplies the right context,
validates output, controls tools, enforces permissions and records what happened.

### Intermediate

**6. How does `Depends` differ from the ASP.NET Core container?**
ASP.NET Core registers services centrally with singleton, scoped or transient lifetimes.
FastAPI resolves a graph of callables declared on each endpoint. A result is reused within
one request by default, which resembles scoped. For a singleton you cache the provider,
for example with `lru_cache`. Tests replace providers through `dependency_overrides`.

**7. When would you declare an endpoint `def` rather than `async def`?**
Use `async def` when the work is awaited. Use `def` for blocking libraries, because FastAPI
runs those in a thread pool. Blocking inside `async def` stalls the event loop, and with it
every other request in that process.

**8. Why use a `ContextVar` for the request ID?**
Many requests interleave on one thread. A global would be overwritten, and thread-local
storage is shared by every coroutine on that thread. A `ContextVar` follows the task, like
`AsyncLocal<T>`.

**9. Liveness or readiness: which should check the database?**
Readiness. Failing readiness stops traffic to the instance. Failing liveness restarts it,
which does not repair a database and can turn an outage into a restart loop.

**10. Why validate a request ID header?**
It is untrusted and gets copied to logs and responses. Limiting its length and characters
prevents log forging and oversized values. It should be used only for tracing, never for
authorization.

### Senior scenarios

**11. A team wants the AI service to read MongoDB directly because it is faster. Your view?**
I would measure the extra hop first; it is usually small beside model latency. Direct reads
mean implementing patient-level authorization and audit twice, and a mismatch is a data
breach. I would keep the patient service as the owner and improve it: one purpose-built
endpoint returning everything needed for context, parallel calls, and short-lived caching
keyed by both user and patient. If a separate read model were truly needed, it would have
one owner, minimal fields and the same authorization rules.

**12. The assistant omitted a documented allergy from a summary. How do you investigate?**
Work backwards from the evidence. Using the request ID, check whether the allergy was in
the source record, whether retrieval returned it, whether it survived token trimming, and
whether it was in the final prompt. Missing before the model means a context fault: fix it
by making allergies mandatory, never trimmed. Present in the prompt but missing in the
output means a generation fault: add a deterministic check comparing the summary with the
record. Either way, add the case to the regression dataset, and review earlier summaries
that may be affected.

**13. Compliance finds patient numbers in the AI service logs. What do you do?**
Contain first: restrict access to the logs, stop the leak, and involve the privacy team,
who decide on notification and retention. Then find the route in: URLs, exception text or
debug logging of prompts. Fix it by design with route templates, an allow-list of log
fields, and a test that fails if an identifier appears. Check copies too, such as log
exports, traces and backups.

**14. A prompt says "only discuss patients assigned to this doctor". Is that enough?**
No. The model can be manipulated or simply wrong, and the data is already in its context by
then. Authorization must happen before retrieval, in code, using the authenticated user's
identity. Data the doctor may not see should never reach the prompt. The instruction can
stay as extra guidance, but not as the control.

**15. Would you build the business API and the AI features as separate services or as one?**
Start with one application split into modules, unless there is a clear reason not to.
Separate services pay off when teams release independently, languages differ, or the parts
scale differently. The cost is a network hop, extra pipelines and a contract to maintain. I
would run slow document processing as a separate worker from the same codebase early,
because it must not compete with web requests. The key is the module boundary: AI code asks
the clinic module for data and passes the user's identity. Keep that clean and a later split
is manageable.
