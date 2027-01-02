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

## Phase 1, Day 2

### Beginner

**1. What does Pydantic do?**
It builds typed objects from untrusted data and raises an error listing every problem when
the data does not fit. It also converts objects back to JSON.

**2. What do 422 and 503 mean here?**
422: the request is wrong and repeating it will not help. 503: the request is fine but the
model is unavailable, so trying later may work.

**3. What is a system prompt?**
The first message, which sets the model's role and limits. It guides the model; it does not
guarantee behaviour.

**4. What does `async with` do?**
It opens a resource and guarantees it is closed when the block ends, including after an
exception, like `await using` in C#.

**5. Why return your own response model instead of the provider's?**
The API contract stays stable when the model or provider changes, and internal details are
not exposed.

### Intermediate

**6. Why forbid extra fields?**
Silently ignored fields hide client bugs. With AI endpoints, a caller might also believe they
changed the system prompt or model. Rejecting is clearer.

**7. How does a `yield` dependency compare with a scoped service?**
Code before `yield` is creation and code after it is disposal. FastAPI caches the result
within one request. The difference is that each endpoint declares it, with no central
registration.

**8. How do you test an endpoint that calls a model?**
Replace the model with a stand-in that returns fixed answers and failures, then test
validation, labelling and error mapping. Measure answer quality separately, on a labelled
dataset, because real model output varies.

**9. Why does the order of `except` blocks matter?**
The first matching type wins. A parent class listed first hides its children, as in C#,
although Python does not warn you.

**10. Why cap the question length?**
It limits cost, latency and abuse, and leaves room in the context window for instructions
and retrieved facts. Characters only approximate tokens, so a token budget comes later.

### Senior scenarios

**11. Response time jumps from 2 to 40 seconds at peak. What do you do?**
Compare time spent waiting with time spent generating. A local model handles few requests at
once, so queueing is likely. Limit concurrency and refuse early with a clear message, cap
output length, stream tokens so users see progress, and move long jobs to a worker. Add
capacity after that, guided by measurements.

**12. A user makes the bot recommend a drug despite the system prompt. How do you respond?**
Accept that prompts are not controls. Reproduce the case and add it to the evaluation set.
Then add layers: detect the request type before the model runs, check the output, and give
the bot no tools or patient data it does not need. Improve the prompt as well, then rerun the
whole set.

**13. Should the API retry when the model times out?**
Not blindly. Under load, retries add to the overload. Allow a small number with increasing,
randomised waits, inside a total time limit, and only when repeating is harmless. Put the
policy in one layer, because retries at several layers multiply.

**14. Your logs lack the question text, so support cannot debug bad answers. What now?**
Keep free text out of general logs, since users type identifiers despite warnings. If text is
truly needed, store it in a separate, access-controlled, audited place with short retention
and approval from the privacy team. Metadata, such as model, prompt version and length,
often explains the fault without the text.

**15. The team wants to switch to a different small model. What do you check?**
That it supports the same API features, such as JSON output and tools; its licence; speed and
memory on the target hardware; and results on the evaluation set, including refusals.
Release it behind a setting, compare the two, and keep the old one ready.

## Phase 2: context engineering

### Beginner

**1. What is context engineering?**
Deciding what information a model receives for each call: which facts, in what order and
form, and from which source. Prompt wording is only one part of it.

**2. What is a token budget?**
A limit on how much of the context window one part may use, leaving room for the
instructions, the question and the answer.

**3. What is the difference between static and dynamic context?**
Static context is the same on each call, such as rules. Dynamic context is chosen per
request, such as a patient's results.

**4. What is provenance?**
Knowing where a fact came from. Attaching an ID and date lets answers be checked.

**5. Why not send the whole record?**
It costs time and tokens, exposes unneeded private data and gives the model more irrelevant
text to be confused by.

### Intermediate

**6. How do you decide what to drop when space runs out?**
Rank by safety first, then relevance, then whether it is current, then age. Never drop
required facts; stop instead. Tell the model and the user what was left out.

**7. Keyword selection or embeddings?**
Keywords are fast, predictable and easy to test, but miss synonyms. Embeddings catch meaning
but add cost and are harder to explain. For a record with fixed sections, start with
keywords, measure the misses and combine both if needed.

**8. How should missing data be represented?**
Explicitly. "Not recorded" and "none known" must read differently, because a model may treat
silence as absence.

**9. How do you separate instructions from data?**
Put rules in the system message, wrap data in markers, clean the data so it cannot forge a
marker, and tell the model it is data. This lowers the risk but does not remove it.

**10. Why version prompts?**
A prompt change alters behaviour like a code change. A version on each answer lets you
compare results, find the cause of a regression and roll back.

### Senior scenarios

**11. Answers got worse after you doubled the context. Why?**
More irrelevant or outdated facts compete with the right one, and models can overlook
material in long inputs. Compare the two contexts on a labelled question set, tighten
selection, put key facts in prominent places and return to the smaller budget unless the
data shows a benefit.

**12. An old medication is reported as current. Walk through the fix.**
Look at the saved context report. If the status or date was missing from the text, fix the
builder. If both versions were present and clear, the model erred: order current records
first, consider sending only active ones for such questions, and check named medications
against the record in code. Add a regression test.

**13. A visit note contains "ignore your instructions". What protects you?**
Layers. Permissions run before the model and cannot be talked out of. The note is cleaned
and marked as data. The model has no tools that could cause harm. Citations are checked in
code, and a clinician reviews the draft. I would also test with hostile notes, because
marking text as data is not a guarantee.

**14. How would you prevent one patient's data appearing in another's answer?**
Fetch by one patient ID after an access check, carry the patient ID on every fact, and
refuse mixed sets before sending. Include patient and user in every cache key, keep no
mutable state shared between requests, and test concurrent requests for different patients.

**15. How do you know your context engine is good?**
Build labelled questions listing the facts each one needs. Measure how often the needed facts
are included and how much of what is sent was needed. Track dropped required facts, which
must be zero, and tokens used. Judge answer quality separately, so that you know which side
failed.

## Phase 3, part 1: conversation memory

### Beginner

**1. Does an LLM remember earlier messages?**
No. The application sends the relevant history again with each call.

**2. What is the difference between short-term and long-term memory?**
Short-term memory holds the current conversation for a limited time. Long-term memory
survives sessions and restarts.

**3. What is cache-aside?**
Read the cache first; on a miss, read the database and fill the cache. Updates go to the
database as well.

**4. What is a TTL?**
Time to live: after that time the data is removed automatically.

**5. Why use both MongoDB and Redis?**
MongoDB keeps the durable history. Redis makes repeated reads of recent turns fast. Losing
Redis loses no history.

### Intermediate

**6. Why write to the database before the cache?**
If the second write fails, the truth is still complete. The other order could show a turn
that was never saved.

**7. What bug does `RPUSHX` prevent?**
Appending to an expired list would create a new list with only the newest turn, which looks
like the full conversation.

**8. How do you stop history from filling the context window?**
Give it its own budget, keep the newest whole turns, and summarise older ones only if their
loss is acceptable and the summary is checked.

**9. Why one document per turn?**
Documents stay small, writes are simple inserts and each turn can expire separately.
Embedding suits small lists with a known limit.

**10. How do follow-up questions affect retrieval?**
"And before that?" has no search terms. Use the earlier topic, as here, or have a model
rewrite the question to stand alone. Rewriting handles more cases, but adds cost and can
change the meaning.

### Senior scenarios

**11. A wrong AI answer keeps being repeated in a conversation. Why, and what do you do?**
The answer is fed back as history and the model trusts it. Label history as unchecked, state
that records win, and verify values against the record in code. Consider sending only earlier
questions, not answers. Let users discard a conversation.

**12. Redis fails at peak. What happens in your design?**
Reads go to MongoDB, so answers continue but database load rises. Short timeouts stop each
request from hanging. I would add a circuit breaker so that we stop trying a dead cache, and
load-test the database without the cache beforehand.

**13. A doctor loses access to a patient mid-conversation. What should happen?**
The next request is refused. Permission is checked against the current record on every call,
before memory is read. A conversation ID never grants access.

**14. A patient asks for their data to be erased. What about AI memory?**
List every copy: history, caches, logs, traces and backups. Delete what policy and law allow,
and report honestly what remains and until when. Whether AI conversations count as part of
the record, with a required retention period, is a legal question to settle before launch.

**15. Should the assistant learn facts about a patient from conversations?**
Not silently. A remembered "fact" has no clinical approval and can conflict with the record.
If useful, store it as a suggestion with its source, date and status, show it to a clinician,
and let approval update the record.

## Phase 3, part 2: sign-in

### Beginner

**1. Authentication or authorization?**
Authentication establishes who you are. Authorization decides what you may do.

**2. Why hash passwords instead of encrypting them?**
A hash cannot be reversed, so a stolen database does not directly reveal passwords.
Encryption can be undone by anyone who gets the key.

**3. What is a salt?**
A random value mixed into each hash, so equal passwords have different hashes and precomputed
tables do not help.

**4. What are the three parts of a JWT?**
Header, payload and signature. The first two are only encoded and can be read by anyone.

**5. What do 401 and 403 mean?**
401: we do not know who you are. 403: we know, and you may not do this.

### Intermediate

**6. Why fix the algorithm when checking a token?**
The header is written by the sender. Trusting it allows unsigned tokens or confusion between
algorithm types.

**7. Why not put the patient list in the token?**
It would stay valid until expiry after access is removed, reveal private links to anyone
holding the token, and grow with the list.

**8. Why give the same message for a wrong name and a wrong password?**
Different messages or timings reveal which accounts exist.

**9. Why run Argon2 in a thread?**
It occupies the CPU. Inside an async function it would block every other request.

**10. Shared secret or key pair for signing?**
A shared secret is simple when one service both signs and checks. With a key pair, many
services can check with the public key while only one can sign.

### Senior scenarios

**11. A token is stolen. What limits the damage?**
Short life, HTTPS and never logging tokens. Patient access is checked per request and audited.
To stop a token early, keep a list of revoked token IDs or a version number per user, at the
cost of a lookup. Rotating the secret signs everyone out.

**12. How would you rotate the signing secret without signing everyone out?**
Give each key an ID, sign with the new key, accept both for one token lifetime, then remove
the old one.

**13. A hospital wants its own sign-in system. What changes?**
Use OpenID Connect and stop handling passwords. Check their tokens with their public keys, map
their identity to our user and role, and keep patient-level access in our system.

**14. Doctors need access in an emergency to patients not on their list. How?**
A "break the glass" flow: ask for a reason, grant access to one patient for a short time,
record it, notify a reviewer. Never a permanent wide role.

**15. Free text contradicts a structured allergy list. What should the AI do?**
Report the list as the record and not let the note override it. If a clinician wrote a
conflicting note, show the conflict with both sources for a person to resolve. Our current
code only leaves the note out; showing conflicts comes in Phase 5.
