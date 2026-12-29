# Request Flow: One Learner Question (ch14)

This sequence follows one question from `POST /v1/sessions/{session_id}/messages` through the eligibility check, passage retrieval, the stored-note lookup, the answer model and the memory writes, then back to the learner. The answer carries a citation to the top passage, and a possible misconception becomes a pending note that waits for consent.

```mermaid
sequenceDiagram
    participant Client as Learner client
    participant API as app/main.py
    participant Agent as TutorAgent
    participant Tools as app/tools.py
    participant Model as AnswerModel
    participant Store as Store
    Client->>API: POST /v1/sessions/session_id/messages with X-Learner-Id
    API->>Tools: get_learner (verify header)
    API->>Agent: handle(learner_id, session_id, question)
    Agent->>Tools: is_eligible (adult only), mask_sensitive
    Agent->>Tools: search_passages (top k)
    Tools->>Store: passage records
    Store-->>Tools: passages
    Agent->>Model: answer(question, passages)
    Model-->>Agent: answer text
    Agent->>Tools: list_notes (stored, same topic)
    Agent->>Model: misconception(question)
    alt misconception phrasing
        Agent->>Tools: propose_note (status pending)
    end
    Agent->>Tools: remember_session_turn (user and assistant)
    Tools->>Store: write session turns
    Agent-->>API: Reply with citations and trace
    API-->>Client: 200 ReplyOut
```
