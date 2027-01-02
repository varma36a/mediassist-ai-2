# Context engineering

**Goal:** give the model the smallest set of facts that can answer the question safely.

## Pipeline

```mermaid
flowchart TD
    Q[Question and user] --> P[ClinicService: may this user see this patient?]
    P -->|no| N[404]
    P -->|yes| B[PatientContextBuilder: record to labelled facts]
    B --> S[Select: sections the question needs]
    S --> R[Prioritise: required, current, newest]
    R --> F[Fit: stay within the token budget]
    F --> V[ContextValidator: safe to send?]
    V -->|no| X[Stop, 500, model not called]
    V -->|yes| M[PromptManager: rules and data kept apart]
    M --> L[Local model]
    L --> C[Check citations in code]
```

## Components

| Class | Job | Must not |
|---|---|---|
| `PatientContextBuilder` | Turn a record into labelled facts | Decide relevance |
| `TokenManager` | Estimate size against the budget | Claim an exact count |
| `ContextManager` | Select, order, fit and render | Fetch data |
| `ContextValidator` | Refuse unsafe context | Repair it silently |
| `PromptManager` | Combine rules, facts and question | Contain patient logic |

## Rules

1. **Profile and allergies are always sent.** If they do not fit, the request stops.
2. **Every fact carries a source ID and, where one exists, a date.**
3. **What was left out is stated,** so the model is less likely to say "there are none".
4. **"Not recorded" and "none known" are different facts.**
5. **Record text is untrusted.** It stays on one line and cannot close the `<records>` tag.
6. **The patient's name is not sent.** The model does not need it.
7. **One patient per context,** checked again just before sending.

## Trade-offs

| Decision | Alternative | Why this one, for now |
|---|---|---|
| Keywords choose sections | Embeddings, or asking a model | Instant, free, testable; weak on synonyms |
| Estimated tokens | The model's own tokenizer | No dependency on one model; less exact |
| Leave whole facts out | Summarise them | Summaries can lose or invent details |
| Show 404 for no access | Show 403 | Does not reveal that a patient exists |

## Known limits

- Visit notes are also found by shared words, whatever the section. "Tablets" still does not
  find a note that says "doses"; Phase 4 adds search by meaning.
- Follow-ups with no keywords use the sections of the latest question that had some.
- Keyword matching misses synonyms and other languages. Unmatched questions get every
  section, which is safe but larger. A question that matches the *wrong* section is worse:
  its facts are listed only as "not shown".
- Escaping stops a note from closing our data block. It does **not** stop the model from
  being influenced by words inside that block. Phase 5 and Phase 9 go further.
- A valid citation proves the source exists, not that the answer matches it.
- Ollama has its own context limit for each model. Our budget must stay well below it,
  or text could be cut without our knowledge.
