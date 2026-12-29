# MCP and Agent Tool Invocations (ch14)

This sequence shows how the agent calls its local tools and how an MCP client reaches the same functions through the FastMCP server. The MCP server exposes passage search, stored-note listing and note deletion, and it never writes a note. Note creation is reachable only from the agent, and the stored state needs the learner's consent.

```mermaid
sequenceDiagram
    participant Agent as TutorAgent
    participant Tools as app/tools.py
    participant MCPClient as MCP client (stdio)
    participant MCP as app/mcp_server.py
    participant Store as Store
    Agent->>Tools: search_passages (course.search path)
    Agent->>Tools: propose_note (pending only)
    Tools->>Store: write learner_note with status pending
    MCPClient->>MCP: course.search (query, k)
    MCP->>Tools: search_passages
    MCPClient->>MCP: memory.notes (learner_id)
    MCP->>Tools: list_notes (status stored)
    MCPClient->>MCP: memory.forget (learner_id)
    MCP->>Tools: delete_all_notes
    Tools->>Store: delete learner notes
```
