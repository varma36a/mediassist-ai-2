# Phase 3, part 1: conversation memory

The model forgets everything between calls. You will build the part that remembers, so a
doctor can ask "And the one before that?"

## A. Concepts

| Kind of memory | Meaning | Here |
|---|---|---|
| Short-term | The last few turns, kept briefly | Redis, 30 minutes |
| Long-term | Kept across sessions | MongoDB, 30 days |
| Episodic | What happened, and when | Each saved question and answer |
| Semantic | General facts learned over time | Not built; risky for clinical data |
| Persistent state | Survives a restart | MongoDB |

**The most important rule: memory is not the medical record.** An earlier AI answer may be
wrong. If we fed it back as a fact, one mistake would support the next. So earlier answers
are labelled as unchecked drafts, kept apart from `<records>`, and the records always win.

**Cache-aside** is the pattern you know from `IDistributedCache`: look in the cache; on a
miss, read the database and fill the cache.

## B. Why is it needed?

Without memory each question must repeat everything. With careless memory you get worse
problems: another patient's details, old mistakes treated as facts, and data kept forever.

## C. Architecture

```mermaid
flowchart TD
    Q[Question with conversation ID] --> P[Permission check, every time]
    P --> C{Turns in Redis?}
    C -->|yes| T[Recent turns]
    C -->|no, or Redis is down| M[(MongoDB)]
    M --> F[Fill Redis]
    F --> T
    T --> S[Choose record sections, using earlier questions if needed]
    S --> L[Model: records + unchecked conversation + question]
    L --> W[Save to MongoDB, then Redis]
```

## D. Real-world example

A doctor asks for the latest HbA1c, then "And the one before that?" The second question
names no topic. The system sees that the last topic was lab results, sends those again, and
includes the earlier question so the model knows what "that" means.

## E and F. The code, explained

### `app/ai/memory/models.py`

`ConversationKey` joins the conversation ID, the user and the patient. Every read, write and
delete uses all three, so knowing an ID is not enough. As a frozen dataclass it can be a
dictionary key, like a C# `record`.

### `app/ai/memory/store.py`

- `MongoConversationStore` saves **one document per turn**. One document per conversation
  would keep growing towards MongoDB's 16 MB limit.
- `expires_at` with a TTL index makes MongoDB delete old turns itself. It checks roughly
  once a minute, so deletion is not instant.
- `latest` sorts newest first to take the last few, then reverses them into reading order.

### `app/ai/memory/cache.py`

- `lrange`, `rpush` and `ltrim` work on a Redis list: read it, add to the end, keep the end.
- `rpushx` adds **only if the list exists**. Suppose the list expired after turn 5. A plain
  `rpush` would create a list holding only turn 6, which would look like the whole
  conversation. Instead we do nothing, and the next read refills it from MongoDB.
- `pipeline(transaction=True)` sends the commands together as one unit.

### `app/ai/memory/service.py`

- Writes go to MongoDB first: it holds the truth and Redis is a copy.
- If Redis fails while reading or saving, we log it and carry on with MongoDB.
- If Redis fails while **deleting**, we stop. Saying "deleted" while a copy remains is false.

### `app/storage.py` and `app/main.py`

`lifespan` opens connections before the app takes requests and closes them at shutdown, like
`IHostedService`. If MongoDB cannot be reached the app refuses to start.

### `app/ai/context/prompts.py`

Prompt version 2 adds the `<conversation>` block and rule 7. Conversation has its own budget
of 400 tokens. Old turns are dropped first and never cut in half.

### `app/clinic/mongo.py`

Patients now come from MongoDB. `ClinicService` did not change at all, because it depends on
the repository's methods and not on where the data lives.

## G. Dry run

| Step | First question | Follow-up |
|---|---|---|
| Question | "What was the latest HbA1c result?" | "And the one before that?" |
| Conversation ID | None, so a new one is made | Sent back by the caller |
| Redis | Not checked | Empty: read MongoDB, then fill |
| Sections | `lab_results`, from its own words | `lab_results`, from the earlier question |
| Prompt | Records + question | Records + conversation + question |
| Save | MongoDB only; no list in Redis yet | MongoDB, then Redis |

A third question would find the turns in Redis and skip MongoDB for them.

## H. Testing

`uv run pytest` should report **68 passed, 2 skipped**. The two skipped tests need real
databases. With the databases running (`./scripts/run.sh` starts them), run in `backend/`:

```bash
MEDIASSIST_TEST_REDIS_URL=redis://127.0.0.1:6380/1 \
MEDIASSIST_TEST_MONGO_URL=mongodb://127.0.0.1:27018 \
uv run pytest
```

Expected: **70 passed**. The MongoDB test uses its own temporary database and removes it.

| Kind | Examples |
|---|---|
| Positive | Follow-up keeps its topic; second read comes from the cache |
| Negative | Another doctor or patient cannot read the conversation |
| Edge | Cache expires mid-conversation; oldest turns dropped whole |
| Failure | Redis down still answers; a failed save still returns the answer, with a warning |

## I. Your assignment

1. Ask a question, copy the `conversation_id`, then ask a follow-up with it.
2. Use `/context` with that ID and find your earlier question in `conversation_text`.
3. Stop Redis with `docker compose -f infra/docker-compose.yml stop redis`, ask again, and
   find the warning in the log. Start it again with `start redis`.
4. Think: the patient's record is corrected after the AI answered from the old value. The
   doctor then asks a follow-up. Which value should win, and which line of our prompt says so?

## J. Interview preparation

See "Phase 3, part 1" in `docs/interview-questions.md`.

## K. Completion checklist

- [ ] A follow-up question works on my Mac
- [ ] I can explain why `rpushx` is used instead of `rpush`
- [ ] I can explain why MongoDB is written before Redis
- [ ] I can explain why earlier AI answers are not facts
- [ ] 70 tests pass with the real databases
