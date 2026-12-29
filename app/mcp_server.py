"""MCP server exposing the tutor's retrieval and memory tools (Model Context Protocol, official Python SDK / FastMCP).

Run over stdio for an MCP client:  python -m app.mcp_server
The learner_id is the verified identity the host passes in. Storing a note is not an MCP tool: a learner's
consent is given on the REST API only.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from app import tools as tutor_tools
from app.config import get_settings
from app.store import Store, build_store

mcp = FastMCP("tutor-memory")
_store: Store | None = None


def bind_store(store: Store) -> None:
    global _store
    _store = store


def _s() -> Store:
    global _store
    if _store is None:
        bind_store(build_store(get_settings().database_url))
    assert _store is not None
    return _store


@mcp.tool(name="course.search")
def course_search(query: str, k: int = 5) -> list[dict[str, Any]]:
    """Course passages that match the query, with ids for citation."""
    return tutor_tools.search_passages(_s(), query, k)


@mcp.tool(name="memory.notes")
def memory_notes(learner_id: str) -> list[dict[str, Any]]:
    """The learner's stored long-term notes (topic and kind only; no raw chat text is stored)."""
    return tutor_tools.list_notes(_s(), learner_id, status="stored")


@mcp.tool(name="memory.forget")
def memory_forget(learner_id: str) -> dict[str, Any]:
    """Delete every note for the learner, pending or stored."""
    return {"deleted": tutor_tools.delete_all_notes(_s(), learner_id)}


if __name__ == "__main__":
    mcp.run()
