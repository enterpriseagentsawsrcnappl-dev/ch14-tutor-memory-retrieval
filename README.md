# Tutor Agent with Session and Long-Term Memory (ch14)

An online-course tutor. It answers a learner's question from course passages and cites the passage it used.
It keeps two kinds of memory: session memory for the current conversation, and long-term learner notes that are
stored only after the learner agrees. Learners can delete their notes. All data is synthetic, and the tutor is for
adult learners only.

This is a teaching exercise for chapter 14. The code runs locally with no AWS credentials. It is not production code.

## Architecture and flow diagrams

Short forms. Full diagrams with notes are in [docs/architecture.md](docs/architecture.md), [docs/request-flow.md](docs/request-flow.md), [docs/agentic-flow.md](docs/agentic-flow.md) and [docs/mcp-agent-invocations.md](docs/mcp-agent-invocations.md).

Components:

```mermaid
flowchart LR
    Learner["Learner (X-Learner-Id)"] --> API["app/main.py FastAPI"]
    API --> Agent["app/agent.py TutorAgent"]
    Agent --> Tools["app/tools.py retrieval and memory"]
    Tools --> Store["app/store.py Store"]
```

Request flow:

```mermaid
sequenceDiagram
    participant Client as Learner client
    participant API as app/main.py
    participant Agent as TutorAgent
    participant Store as Store
    Client->>API: POST /v1/sessions/session_id/messages
    API->>Agent: handle(learner_id, session_id, question)
    Agent->>Store: passages, notes, session turns
    API-->>Client: 200 ReplyOut with citations
```

Agentic flow:

```mermaid
stateDiagram-v2
    [*] --> Authenticate
    Authenticate --> Denied: unknown or not adult
    Authenticate --> Retrieve: eligible
    Retrieve --> Answer: passage cited
    Retrieve --> NotCovered: no passage
    Answer --> PendingNote: misconception
    PendingNote --> Stored: learner agrees
    PendingNote --> Discarded: learner declines
    Stored --> [*]
    Discarded --> [*]
    NotCovered --> [*]
    Answer --> [*]
    Denied --> [*]
```

MCP and agent tool invocations:

```mermaid
sequenceDiagram
    participant Agent as TutorAgent
    participant MCP as app/mcp_server.py (FastMCP)
    participant Tools as app/tools.py
    Agent->>Tools: search_passages, propose_note
    MCP->>Tools: course.search, memory.notes
    MCP->>Tools: memory.forget (delete_all_notes)
```

## Architecture

```
learner (X-Learner-Id set by gateway)
   │
   ▼
TutorAgent (plain loop, app/agent.py)
   1. authenticate; eligibility (adult only)            deny by default
   2. retrieve course passages (BM25-style, top k=5)    ◄── "passage" records
   3. consult stored notes on the top passage's topic   ◄── "learner_note" (status=stored)
   4. answer from the top passage, with a citation
   5. misconception phrasing? create a PENDING note     ◄── waits for the learner's consent
   6. remember the turn for this session                ◄── "session_turn" (short term)
```

| Memory | Record kind | Lifetime | Written when |
|--------|-------------|----------|--------------|
| Session context | `session_turn` | Deleted when the session closes, unless the learner opted in | Every turn (masked) |
| Learner notes | `learner_note` | Until the learner deletes them | Only after the learner agrees (`status` goes pending to stored) |

| File | Role |
|------|------|
| `app/agent.py` | The tutor loop and the reply shape |
| `app/tools.py` | Retrieval, session memory, consent, note deletion, designer review, masking |
| `app/llm.py` | Answer model: deterministic extractive `OfflineModel`; Bedrock Converse adapter (not exercised) |
| `app/mcp_server.py` | FastMCP server: retrieval and memory tools; storing a note is not an MCP tool |
| `app/main.py` | REST API with Swagger at `/docs` and OpenAPI at `/openapi.json` |
| `app/store.py` | Store protocol (with `delete`), MemoryStore and PostgresStore |
| `app/seed.py`, `app/config.py` | Synthetic learners and 12 course passages, settings (`TUTOR_` prefix) |

Key rules:

- The learner comes from the verified `X-Learner-Id` header, never from the body. Another learner's note returns 404.
- A note is `pending` until the learner calls the consent endpoint. Only then is it `stored`. The agent never stores a note itself.
- A note's text is a template about the topic. `propose_note` refuses text that copies the learner's message, so no raw chat text reaches long-term storage.
- Session turns and replies are masked for card numbers and email addresses.
- The tutor does not guess: when no passage matches, it says the topic is not covered.
- Learning designers see pseudonyms, topics and statuses at `/v1/review/notes`, not learner ids.
- Minors (`age_band` other than `adult`) are refused with 403. This is an explicit scope limit.
- No LangGraph: the flow has one step per turn and a consent record, so a plain loop is enough.

## Endpoints

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/health/live`, `/health/ready` | none | Probes |
| POST | `/v1/sessions/{session_id}/messages` | `X-Learner-Id` | Ask a question; cited answer, maybe a pending note |
| GET | `/v1/sessions/{session_id}/turns` | `X-Learner-Id` | Session memory for this conversation |
| POST | `/v1/sessions/{session_id}/close` | `X-Learner-Id` | End the session; turns are deleted unless opted in |
| GET | `/v1/course/passages?query=&k=` | none | Retrieval over course passages |
| GET | `/v1/learners/me/notes?status=` | `X-Learner-Id` | The learner's notes |
| POST | `/v1/learners/me/notes/{note_id}/consent` | `X-Learner-Id` | `{"agree": true}` stores the note; `false` discards it |
| PUT | `/v1/learners/me/memory-opt-in` | `X-Learner-Id` | Keep session turns after close (`{"opt_in": true}`) |
| DELETE | `/v1/learners/me/notes` | `X-Learner-Id` | Delete all the learner's notes (pending and stored) |
| GET | `/v1/review/notes` | `X-Staff-Role: learning-designer` | What the tutor remembers, by pseudonym |

Errors use `{"code", "message"}`. Interactive docs: http://localhost:19014/docs.

## MCP tools

Run over stdio with `python -m app.mcp_server`.

| Tool | Arguments | Returns |
|------|-----------|---------|
| `course.search` | `query`, `k` | Matching passages with ids |
| `memory.notes` | `learner_id` | The learner's stored notes |
| `memory.forget` | `learner_id` | Number of notes deleted |

## Run with Docker Compose

```
docker compose up --build
curl -X POST -H "X-Learner-Id: LRN-0001" -H "Content-Type: application/json" \
     -d '{"question":"How do I find the average of a set of numbers?"}' \
     http://localhost:19014/v1/sessions/demo-1/messages
docker compose down
```

Ports: API `19014`, PostgreSQL `25014`. Synthetic learners: `LRN-0001` and `LRN-0002` (adults), `LRN-0003` (under 18, refused).

### Verified results (Docker Compose, this machine)

- `GET /health/live` returned `{"status":"ok"}`.
- `POST /v1/sessions/demo-1/messages` as LRN-0001 for the average question returned the mean passage with citation `[STAT-101-mean]`, `handled: true`.
- The same route as LRN-0003 returned HTTP 403 `not_eligible`.
- `GET /v1/course/passages?query=dot product&k=2` returned the dot-product passage first.
- `POST /v1/sessions/demo-1/close` deleted the 2 turns of that session.

## Tests

```
python -m pytest -q tests/unit --cov=app --cov-report=term
```

Measured: **41 passed**, line coverage **94%** of `app/`. Uncovered lines are the Bedrock adapter and the
PostgresStore (exercised by the Compose check above).

Tests named after the acceptance criteria and rules:

- `test_retrieval_recall_at_5_is_at_least_0_8_on_60_labelled_questions`
- `test_answers_cite_the_course_passage_used`
- `test_deletion_removes_all_notes_end_to_end` (API test)
- `test_no_raw_transcript_is_found_in_long_term_storage`
- `test_note_is_stored_only_after_the_learner_agrees`
- `test_session_turns_are_deleted_when_the_session_closes` and `test_session_turns_are_kept_when_the_learner_opted_in`
- `test_minor_learner_is_refused_and_nothing_is_stored`
- `test_another_learner_cannot_consent_to_a_note`

**Caveat on recall.** The 60 labelled questions were written for this project, five per passage, against 12
synthetic passages. The retriever is lexical, so the test measures that retriever on this set. It is not a measured
recall on real course material, and it does not use embeddings or pgvector.

## Not exercised

- **Amazon Bedrock AgentCore Memory**: session and long-term memory are records in the Store, with the rules above in app code.
- **Amazon Bedrock Knowledge Bases** and **Amazon OpenSearch Serverless** (vector search): retrieval is lexical and local. No AWS search is called.
- **Amazon DynamoDB** (learner profile) and **AWS KMS** (encryption at rest): not called. The Compose database is local PostgreSQL with no KMS key.
- **Amazon Bedrock** answer model (`BedrockModel`, `TUTOR_MODEL_PROVIDER=bedrock`): not called by any test.
- **24-hour deletion SLA**: deletion completes in the request; no asynchronous deletion job exists to measure.
- **Recall on real course material**: see the caveat above.
- Grading, certification and use of real learner records are out of scope.
- Production readiness is not claimed from local tests.
