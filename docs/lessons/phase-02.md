# Phase 2: context engineering

You will build the part that decides what the model sees. Read this beside
`docs/context-engineering.md`, which holds the design.

## A. Concepts

- **Context window:** the most text a model can handle in one call, counted in tokens.
- **Token:** a piece of text, often part of a word. "Hypertension" may be several tokens.
- **Token budget:** the share of the window you allow for one purpose. Ours is 1,200 tokens
  for patient facts.
- **Static context:** the same on every call, such as the rules in the system prompt.
- **Dynamic context:** chosen for this question, such as lab results.
- **Selection, prioritisation, compression:** choose what is relevant, order it, then shrink
  it if needed. We leave whole facts out rather than summarise them.
- **Provenance:** where each fact came from. Ours is the source ID and date.
- **Isolation:** one patient's facts never mix with another's.
- **Overflow:** too much text for the window. Something is lost, perhaps silently.

In .NET terms, you would not return an `IQueryable<Patient>` with every navigation property
to a page. You project to a view model. Context engineering is that projection, for a reader
that has limited space and can be misled by clutter.

## B. Why is it needed?

Sending the whole record is slower, costs more on paid models, exposes more private data and
gives the model more chances to pick the wrong number. A small model feels this most.

## C. Architecture

See the pipeline diagram in `docs/context-engineering.md`.

## D. Real-world example

Before an appointment a doctor asks, "What was the latest HbA1c?" The system sends four lab
results, the allergy and basic profile. It leaves out nine other records and says so.

## E and F. The code, explained

### `app/clinic/`: the data and its door

- `models.py`: `PatientId` accepts only `SYN-0000` style IDs, so real numbers are refused.
  `frozen=True` makes objects read-only, like a C# `record` with `init` properties.
- `repository.py`: `Protocol` is an interface matched by shape. `JsonClinicRepository` never
  says it implements it. In Phase 3 a MongoDB version takes its place.
- `service.py`: every read needs a `User`. A doctor asking for someone else's patient gets
  the same answer as for a patient who does not exist.

### `app/ai/context/`: the engine

- `builder.py`: one record becomes many `ContextItem` objects. `required=True` marks facts
  that may never be dropped.
- `tokens.py`: divides characters by 3. It is a rough, cautious estimate. The API response
  shows `estimated_tokens` (facts only) beside `actual_prompt_tokens` (the whole prompt).
- `manager.py`: `sections_for` picks sections. `sorted(..., key=...)` works like
  `OrderBy().ThenBy()`: current first, then newest. The loop then adds each fact only if the
  *whole rendered text* still fits.
- `validator.py`: raises an error instead of fixing problems. A wrong context is worse than
  no answer.
- `prompts.py`: the prompt has a version, `patient-ask-v1`, returned with every answer. When
  quality changes, you can tell which prompt was used.

### `app/ai/patient_assistant.py`

Runs the steps in order. `check_citations` compares the IDs in the answer with the IDs we
sent. The model claims; code verifies.

### `app/api/`

- `patients.py`: `/context` shows what the model *would* see; `/ask` gets an answer.
- `dependencies.py`: the wiring, like service registrations.
- `errors.py`: maps known failures to safe responses.

**Replaced in Phase 3, part 2 by real sign-in.** **The `X-Demo-User` header is not security.** Anyone can type any name. It exists so
permission checks have a user to check, it works only in development and test, and real
sign-in replaces it in Phase 3.

## G. Dry run

`dr-rao` asks about `SYN-0001`: "What was the latest HbA1c result?"

| Step | Result |
|---|---|
| 1. Access | SYN-0001 is on dr-rao's list, so allowed |
| 2. Build | 16 facts, 3 of them required |
| 3. Select | "HbA1c" and "result" match `lab_results` only |
| 4. Prioritise | LAB-101 and LAB-103, then LAB-102, then LAB-104 |
| 5. Fit | About 162 of 1,200 tokens, so all four labs fit |
| 6. Leave out | 3 conditions, 3 medications, 3 visits: `not_relevant` |
| 7. Validate | One patient, unique IDs, allergy present, within budget |
| 8. Prompt | Rules in the system message; facts and question in the user message |
| 9. Model | Writes an answer that should cite `[LAB-101]` |
| 10. Check | LAB-101 was sent, so the citation is valid |

## H. Testing

`uv run pytest` should report **53 passed**.

| Kind | Examples |
|---|---|
| Positive | Lab question sends labs; answer returns sources |
| Negative | Unknown user 401; another doctor's patient 404; real-looking ID 422 |
| Edge | "available" does not match "lab"; missing allergies differ from none |
| Failure | Budget too small, mixed patients or duplicate IDs stop before the model |
| Architecture | AI code that imports patient storage fails the build |

## I. Your assignment

A doctor asks: "Is her kidney function okay?" Try it on `/context` for `SYN-0001`.

1. Which sections are sent, and why?
2. Add words so that kidney questions select lab results.
3. Write the test first and watch it fail.
4. Now ask "Has she had any problems with her tablets?" Which visit note would help, and is
   it sent? What does that tell you about keyword selection?

## J. Interview preparation

See "Phase 2" in `docs/interview-questions.md`.

## K. Completion checklist

- [ ] `/context` shows me the exact text the model receives
- [ ] I can explain why allergies are always included
- [ ] I can explain why the engine stops rather than trims a required fact
- [ ] I can name one thing a valid citation does not prove
- [ ] 53 tests pass on my Mac
- [ ] Kidney questions select lab results, with a test
