# Agentic Flow: Tutor Turn and Note Consent (ch14)

This state diagram is the tutor's loop for one turn, taken from `TutorAgent.handle`, followed by the learner's consent decision on a pending note. A learner who is not signed in or is not an adult is denied before retrieval runs. A note is stored only when the learner agrees through the consent route, and the agent itself never stores one.

```mermaid
stateDiagram-v2
    [*] --> Authenticate
    Authenticate --> Denied: unknown learner or not an adult
    Authenticate --> Retrieve: learner eligible
    Retrieve --> NotCovered: no passages found
    Retrieve --> Answer: top passage cited
    NotCovered --> Remember
    Answer --> PendingNote: misconception phrasing
    Answer --> Remember: no misconception
    PendingNote --> Remember
    PendingNote --> Stored: learner agrees (consent route)
    PendingNote --> Discarded: learner declines (consent route)
    Stored --> Deleted: learner deletes all notes
    Remember --> [*]
    Stored --> [*]
    Discarded --> [*]
    Deleted --> [*]
    Denied --> [*]
```
