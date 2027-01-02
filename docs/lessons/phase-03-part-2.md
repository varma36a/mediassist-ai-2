# Phase 3, part 2: sign-in and finding earlier visits

The old `X-Demo-User` header let anyone claim to be a doctor. You will replace it with real
sign-in, and let the assistant find the right earlier visit.

## A. Concepts

Three separate questions, asked in this order:

| Question | Name | If it fails | Where |
|---|---|---|---|
| Who are you? | Authentication | 401 | `app/identity/` |
| May your role do this? | Role authorization | 403 | `get_doctor` |
| May you see *this* patient? | Resource authorization | 404 | `ClinicService` |

| Python | .NET equivalent |
|---|---|
| `OAuth2PasswordBearer` | `AddJwtBearer` |
| `PyJWT` | `JwtSecurityTokenHandler` |
| `argon2-cffi` | `PasswordHasher<TUser>` |
| `Depends(get_doctor)` | `[Authorize(Roles = "doctor")]` |
| `SecretStr` | User secrets plus care with logging |

- **Hashing is one way.** We never store or recover the password; we hash the attempt and
  compare. **Encryption** can be reversed with a key.
- **A JWT is signed, not encrypted.** Anyone holding it can read it, but nobody can change it
  without the secret. So it holds only a user ID.

## B. Why is it needed?

Everything built so far trusted the caller's name. Without sign-in, patient permissions and
the audit trail of Phase 9 would mean nothing.

## C. Architecture

```mermaid
sequenceDiagram
    participant D as Doctor
    participant A as API
    participant I as Identity
    participant C as Clinic
    D->>A: name and password
    A->>I: compare with the stored hash
    I-->>D: signed token, valid 30 minutes
    D->>A: question + token
    A->>I: is the token valid, and who is it?
    A->>A: is the role doctor?
    A->>C: may this doctor see this patient?
    C-->>A: record, or "not found"
```

## D. Real-world example

A doctor moves to another ward at noon. Their token is valid until 12:20, but the patient list
in the database changes at once. Because access is read on every request, they lose those
patients immediately, not at 12:20.

## E and F. The code, explained

### `app/identity/passwords.py`

- Argon2 is slow on purpose: a few dozen milliseconds is nothing for one sign-in, and a wall
  for someone guessing millions.
- `asyncio.to_thread` moves that CPU work off the event loop, like `Task.Run`.
- When the user does not exist we still check a dummy hash. Otherwise a faster reply would
  reveal which names are real.

### `app/identity/tokens.py`

- `algorithms=["HS256"]` is fixed by us. Trusting the algorithm written *in the token* is a
  famous mistake: an attacker writes "none" and skips the signature.
- `require` refuses tokens without an expiry. `iss` and `aud` refuse tokens made for others.

### `app/identity/service.py`

`current_user` takes only the ID from the token and loads the rest from the database.

### `app/api/dependencies.py`

`get_doctor` depends on `get_current_user`, which depends on the token. Endpoints ask for
`DoctorDep` and get a checked doctor or never run.

### `scripts/run.sh`

`ensure_random` creates a secret on your machine the first time. Nothing secret is in Git.

### `app/ai/context/manager.py`: finding visits

- `_topic_words` keeps useful words and cuts endings, so "doses" and "dose" match.
- A visit note sharing a word with the question is included, whatever its section.
- Allergy words are excluded. While testing, "Any allergies?" pulled in the planted note that
  says there are none. The checked allergy list must not compete with free text.

## G. Dry run

`desk-mira`, a receptionist, asks about `SYN-0001`, which is on her list.

| Step | Result |
|---|---|
| Token valid? | Yes, user `desk-mira` |
| Role doctor? | No: **403**, stop |
| Patient check | Never reached |
| Model | Never called |

`dr-rao` asks, "Has she missed any doses of her tablets?" "Doses" and "missed" appear in
VIS-102 ("missing some evening doses"), so that note is sent along with the medications.

## H. Testing

`uv run pytest` should report **91 passed, 2 skipped**.

| Kind | Examples |
|---|---|
| Positive | Sign in, then use the token |
| Negative | Nine bad tokens, each wrong in one way; the old header |
| Edge | Access removed while the token is still valid |
| Failure | No secret: the app refuses to start |

`test_good_claims_are_accepted` matters: it proves the nine bad tokens fail for the reason
named, and not because the test itself is broken.

## I. Your assignment

1. Sign in as `dr-rao`, then as `desk-mira`, and compare the replies from `/ask`.
2. Paste **your own local** token into a small Python script that base64-decodes the middle
   part. What can you read? (Do not paste tokens into websites.)
3. Ask, "Has she had any problems with her tablets?" VIS-102 is relevant but is not sent.
   Why? What kind of search would find it?
4. Think: should a receptionist get 403 or 404 for a patient on her list? And for one who is
   not?

## J. Interview preparation

See "Phase 3, part 2" in `docs/interview-questions.md`.

## K. Completion checklist

- [ ] I can sign in through **Authorize** and ask a question
- [ ] I can explain 401, 403 and 404 in this app
- [ ] I can explain why the token holds no patient list
- [ ] I can explain why the algorithm is fixed in code
- [ ] I know why "tablets" does not find the "doses" note
