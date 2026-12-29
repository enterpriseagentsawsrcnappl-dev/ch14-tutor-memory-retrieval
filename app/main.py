"""HTTP API for the tutor agent. Swagger UI at /docs, OpenAPI at /openapi.json.

The learner comes from the X-Learner-Id header (set by the gateway after sign-in), never from the body.
Learning designers review what the tutor remembers with X-Staff-Role: learning-designer.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import mcp_server
from app.agent import TutorAgent
from app.config import Settings, get_settings
from app.llm import build_model
from app.seed import seed
from app.store import Store, build_store
from app.tools import (
    close_session, decide_note, delete_all_notes, get_learner, is_eligible, list_notes, review_notes,
    search_passages, session_turns, set_memory_opt_in,
)

app = FastAPI(
    title="Tutor Agent with Session and Long-Term Memory (ch14)",
    version="0.1.0",
    description="Answers learner questions from course passages with citations, keeps session memory for the "
                "current conversation, and stores long-term notes only after the learner agrees. Learners can "
                "delete their notes. PRD: PRD-CH14-TUTOR-MEMORY-RETRIEVAL.",
)


class MessageIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000, examples=["Why does one huge value move the mean?"])


class CitationOut(BaseModel):
    passage_id: str
    title: str
    excerpt: str


class ReplyOut(BaseModel):
    session_id: str
    answer: str
    handled: bool
    reason: str
    retrieved_ids: list[str]
    citations: list[CitationOut]
    note_proposal_id: str | None = Field(description="A pending note id, if the learner must consent to remember it.")
    trace: list[str]


class TurnOut(BaseModel):
    role: str
    text: str
    at: float


class CloseOut(BaseModel):
    session_id: str
    deleted_turns: int


class PassageOut(BaseModel):
    id: str
    title: str
    topic: str
    course: str
    score: float
    text: str


class NoteOut(BaseModel):
    id: str
    learner_id: str
    topic: str
    kind: str
    text: str
    status: str = Field(description="pending, stored or discarded")


class ConsentIn(BaseModel):
    agree: bool = Field(description="True stores the note; False discards it.")


class OptInIn(BaseModel):
    opt_in: bool = Field(description="True keeps session turns after a session closes.")


class OptInOut(BaseModel):
    learner_id: str
    opt_in_memory: bool


class DeletionOut(BaseModel):
    deleted_notes: int
    deadline_hours: int
    completed_at: str


class ReviewRowOut(BaseModel):
    learner: str
    topic: str
    kind: str
    status: str
    text: str


class ErrorOut(BaseModel):
    code: str
    message: str


_state: dict[str, Any] = {}


def get_store() -> Store:
    return _state["store"]


def get_agent() -> TutorAgent:
    return _state["agent"]


def get_learner_id(request: Request) -> str:
    learner_id = request.headers.get("X-Learner-Id")
    if not learner_id:
        raise HTTPException(status_code=401, detail={"code": "unauthenticated", "message": "X-Learner-Id header is required"})
    learner = get_learner(get_store(), learner_id)
    if learner is None:
        raise HTTPException(status_code=401, detail={"code": "unauthenticated", "message": "unknown learner"})
    if not is_eligible(learner):
        raise HTTPException(status_code=403, detail={"code": "not_eligible", "message": "the tutor is available to adult learners only"})
    return learner_id


def require_designer(request: Request) -> None:
    if request.headers.get("X-Staff-Role") != "learning-designer":
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "learning designer role required"})


@app.on_event("startup")
def startup() -> None:
    settings: Settings = get_settings()
    store = build_store(settings.database_url)
    seed(store)
    _state["store"] = store
    _state["settings"] = settings
    _state["agent"] = TutorAgent(store, build_model(settings), settings)
    mcp_server.bind_store(store)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content=detail)


@app.get("/health/live", tags=["health"], summary="Liveness probe")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"], summary="Readiness probe")
def ready() -> dict[str, Any]:
    settings = get_settings()
    return {"status": "ok", "model": settings.model_provider, "store": "postgres" if settings.database_url else "memory"}


@app.post("/v1/sessions/{session_id}/messages", response_model=ReplyOut, tags=["tutor"],
          summary="Ask the tutor a question in a session (retrieval, cited answer)",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def ask(session_id: str, body: MessageIn, learner_id: str = Depends(get_learner_id)) -> ReplyOut:
    reply = get_agent().handle(learner_id, session_id, body.question)
    return ReplyOut(session_id=reply.session_id, answer=reply.answer, handled=reply.handled, reason=reply.reason,
                    retrieved_ids=reply.retrieved_ids, citations=[CitationOut(**c) for c in reply.citations],
                    note_proposal_id=reply.note_proposal_id, trace=reply.trace)


@app.get("/v1/sessions/{session_id}/turns", response_model=list[TurnOut], tags=["memory"],
         summary="Short-term session memory for this conversation",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def turns(session_id: str, learner_id: str = Depends(get_learner_id)) -> list[TurnOut]:
    return [TurnOut(role=t["role"], text=t["text"], at=t["at"]) for t in session_turns(get_store(), learner_id, session_id)]


@app.post("/v1/sessions/{session_id}/close", response_model=CloseOut, tags=["memory"],
          summary="End a session: its turns are deleted unless the learner opted in to keep them",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def close(session_id: str, learner_id: str = Depends(get_learner_id)) -> CloseOut:
    return CloseOut(session_id=session_id, deleted_turns=close_session(get_store(), learner_id, session_id))


@app.get("/v1/course/passages", response_model=list[PassageOut], tags=["course"],
         summary="Search course passages (retrieval)")
def passages(query: str = Query("", max_length=300), k: int = Query(5, ge=1, le=10),
             store: Store = Depends(get_store)) -> list[PassageOut]:
    return [PassageOut(**p) for p in search_passages(store, query, k)]


@app.get("/v1/learners/me/notes", response_model=list[NoteOut], tags=["memory"],
         summary="The learner's long-term notes, optionally filtered by status",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def my_notes(status: str | None = None, learner_id: str = Depends(get_learner_id)) -> list[NoteOut]:
    return [NoteOut(**n) for n in list_notes(get_store(), learner_id, status)]


@app.post("/v1/learners/me/notes/{note_id}/consent", response_model=NoteOut, tags=["memory"],
          summary="Learner agrees (stores the note) or declines (discards it)",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}, 409: {"model": ErrorOut}})
def consent(note_id: str, body: ConsentIn, learner_id: str = Depends(get_learner_id)) -> NoteOut:
    try:
        return NoteOut(**decide_note(get_store(), learner_id, note_id, body.agree))
    except KeyError:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "note not found"})
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={"code": "already_decided", "message": str(exc)})


@app.put("/v1/learners/me/memory-opt-in", response_model=OptInOut, tags=["memory"],
         summary="Opt in or out of keeping session turns after a session closes",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def opt_in(body: OptInIn, learner_id: str = Depends(get_learner_id)) -> OptInOut:
    learner = set_memory_opt_in(get_store(), learner_id, body.opt_in)
    return OptInOut(learner_id=learner_id, opt_in_memory=learner["opt_in_memory"])


@app.delete("/v1/learners/me/notes", response_model=DeletionOut, tags=["memory"],
            summary="Delete all of the learner's notes (completed at once; the SLA is 24 hours)",
            responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def forget(learner_id: str = Depends(get_learner_id)) -> DeletionOut:
    deleted = delete_all_notes(get_store(), learner_id)
    return DeletionOut(deleted_notes=deleted, deadline_hours=get_settings().deletion_deadline_hours,
                       completed_at=datetime.now(UTC).isoformat())


@app.get("/v1/review/notes", response_model=list[ReviewRowOut], tags=["review"],
         summary="What the tutor remembers, for learning designers (pseudonyms only)",
         responses={403: {"model": ErrorOut}})
def review(request: Request, store: Store = Depends(get_store)) -> list[ReviewRowOut]:
    require_designer(request)
    return [ReviewRowOut(**row) for row in review_notes(store)]
