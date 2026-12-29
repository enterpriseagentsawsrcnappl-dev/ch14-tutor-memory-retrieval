"""Tutor agent: one turn of conversation, a plain loop with a retrieval step before each answer.

Loop: authenticate and check eligibility -> retrieve course passages -> consult stored notes ->
answer from the passages with a citation -> maybe propose a PENDING note (needs the learner's consent)
-> remember the turn for this session only.
The agent never writes a long-term note by itself: `propose_note` creates a pending record and only the
learner's consent call stores it. No LangGraph: the consent step is a record state change, not a graph.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.config import Settings
from app.llm import AnswerModel
from app.store import Store
from app.tools import (
    get_learner, is_eligible, list_notes, mask_sensitive, propose_note, remember_session_turn, search_passages,
)

NOT_COVERED = "This is not covered in the course material I have, so I will not guess."


@dataclass
class Reply:
    session_id: str
    answer: str
    handled: bool
    reason: str
    retrieved_ids: list[str] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    note_proposal_id: str | None = None
    trace: list[str] = field(default_factory=list)


class TutorAgent:
    def __init__(self, store: Store, model: AnswerModel, settings: Settings, clock: Callable[[], float] = time.time) -> None:
        self._store = store
        self._model = model
        self._settings = settings
        self._clock = clock

    def handle(self, learner_id: str, session_id: str, question: str) -> Reply:
        trace: list[str] = []
        learner = get_learner(self._store, learner_id)
        if learner is None:
            trace.append("auth:denied")
            return Reply(session_id, "Please sign in to use the tutor.", False, "not authenticated", trace=trace)
        if not is_eligible(learner):
            trace.append("eligibility:denied")
            return Reply(session_id, "This tutor is available to adult learners only.", False, "not eligible", trace=trace)

        question = mask_sensitive(question)
        now = self._clock()
        passages = search_passages(self._store, question, self._settings.retrieval_k)
        retrieved = [p["id"] for p in passages]
        trace.append(f"retrieval:{len(passages)}")

        if not passages:
            answer, citations, reason = NOT_COVERED, [], "not in course material"
        else:
            top = passages[0]
            answer = mask_sensitive(self._model.answer(question, passages)) + f" [{top['id']}]"
            citations = [{"passage_id": top["id"], "title": top["title"], "excerpt": top["text"][:160]}]
            reason = "answered from course passages"
            if any(n["topic"] == top["topic"] for n in list_notes(self._store, learner_id, status="stored")):
                answer += " You have a saved note on this topic, so read the passage carefully."
                trace.append("memory:note_used")

        note_id = None
        if passages and self._model.misconception(question):
            note = propose_note(self._store, learner_id, passages[0]["topic"], question)
            note_id = note["id"]
            answer += " Would you like me to remember this to help next time? Reply through the consent endpoint."
            trace.append("note:proposed_pending_consent")

        remember_session_turn(self._store, learner_id, session_id, "user", question, now)
        remember_session_turn(self._store, learner_id, session_id, "assistant", answer, now)
        trace.append(f"reason:{reason}")
        return Reply(session_id, answer, True, reason, retrieved, citations, note_id, trace)
