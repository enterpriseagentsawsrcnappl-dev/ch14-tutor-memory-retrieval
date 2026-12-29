import asyncio

from app import mcp_server
from app.seed import seed
from app.store import MemoryStore
from app.tools import list_notes, propose_note, decide_note


def _names():
    return {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}


def test_mcp_server_exposes_retrieval_and_memory_tools_without_consent():
    assert _names() == {"course.search", "memory.notes", "memory.forget"}


def test_mcp_memory_tools_use_the_bound_store():
    store = MemoryStore()
    seed(store)
    mcp_server.bind_store(store)
    note = propose_note(store, "LRN-0001", "mean", "x")
    decide_note(store, "LRN-0001", note["id"], agree=True)
    stored = str(asyncio.run(mcp_server.mcp.call_tool("memory.notes", {"learner_id": "LRN-0001"})))
    assert "mean" in stored
    asyncio.run(mcp_server.mcp.call_tool("memory.forget", {"learner_id": "LRN-0001"}))
    assert list_notes(store, "LRN-0001") == []
