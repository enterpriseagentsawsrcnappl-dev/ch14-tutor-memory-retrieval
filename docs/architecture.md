# Architecture: Tutor Agent with Session and Long-Term Memory (ch14)

This diagram shows the tutor's routes, the agent loop, the local retrieval and memory tools, and the store that holds passages, session turns and learner notes. Retrieval is lexical and local, standing in for Bedrock Knowledge Bases and OpenSearch, and memory is records in the store rather than AgentCore Memory. The learner id comes from the X-Learner-Id header, and long-term notes are written only after consent.

```mermaid
flowchart LR
    Learner["Learner (X-Learner-Id set by gateway)"] --> API["app/main.py FastAPI routes"]
    API --> Agent["app/agent.py TutorAgent"]
    Agent --> Search["app/tools.py search_passages (local lexical stand-in)"]
    Agent --> Model["app/llm.py AnswerModel (OfflineModel or Bedrock)"]
    Agent --> Memory["app/tools.py session turns and propose_note"]
    API --> Consent["decide_note (consent route)"]
    Search --> Store["app/store.py Store (PostgreSQL or in-memory)"]
    Memory --> Store
    Consent --> Store
    MCP["app/mcp_server.py FastMCP tools"] --> Search
    MCP --> Store
```
