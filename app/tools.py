"""Tools for the tutor. Plain Python; the agent, REST API and MCP server all use them.

Memory kinds, kept apart on purpose:
  - session_turn: the current conversation only. Deleted when the session closes, unless the learner opted in.
  - learner_note: long-term notes. Written only after the learner agrees, never the raw chat text,
    and deleted on request.
The learner id always comes from the verified identity, never from the message.
"""

from __future__ import annotations

import math
import re
from typing import Any

from app.store import Store

CARD_RE = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
STOPWORDS = {"a", "an", "the", "is", "of", "to", "do", "does", "how", "what", "why", "i", "my", "me", "in", "on",
             "and", "or", "for", "when", "with", "it", "be", "are", "that", "this", "from", "by", "at", "as", "so",
             "which", "can", "if", "they", "their", "there", "you", "your", "should", "not", "rather", "than", "one"}


def mask_sensitive(text: str) -> str:
    text = CARD_RE.sub(lambda m: "**** **** **** " + re.sub(r"\D", "", m.group(0))[-4:], text)
    return EMAIL_RE.sub("[email masked]", text)


def _tokens(text: str) -> list[str]:
    out = []
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in STOPWORDS or len(word) < 3:
            continue
        if word.endswith("ies"):
            word = word[:-3] + "y"
        elif word.endswith("s") and len(word) > 3:
            word = word[:-1]
        out.append(word)
    return out


# --- learners and eligibility ---

def get_learner(store: Store, learner_id: str) -> dict[str, Any] | None:
    return store.get("learner", learner_id)


def is_eligible(learner: dict[str, Any]) -> bool:
    """Minors are out of scope for this project: only adult learners get the tutor."""
    return learner.get("age_band") == "adult"


def set_memory_opt_in(store: Store, learner_id: str, opt_in: bool) -> dict[str, Any]:
    learner = store.get("learner", learner_id)
    if learner is None:
        raise KeyError("learner not found")
    learner["opt_in_memory"] = opt_in
    return store.put("learner", learner)


# --- retrieval over course passages (BM25-style lexical scoring, no embeddings offline) ---

def search_passages(store: Store, query: str, k: int = 5) -> list[dict[str, Any]]:
    passages = store.list("passage")
    docs = [set(_tokens(p["title"] + " " + p["topic"] + " " + p["text"])) for p in passages]
    n = len(passages)
    query_terms = set(_tokens(query))
    scored = []
    for passage, doc in zip(passages, docs):
        score = 0.0
        for term in query_terms:
            if term in doc:
                df = sum(1 for d in docs if term in d)
                score += math.log(1 + (n - df + 0.5) / (df + 0.5))
        if score > 0:
            scored.append((round(score, 4), passage))
    scored.sort(key=lambda s: (-s[0], s[1]["id"]))
    return [{"id": p["id"], "title": p["title"], "topic": p["topic"], "course": p["course"],
             "text": p["text"], "score": s} for s, p in scored[:k]]


# --- session memory (short term) ---

def remember_session_turn(store: Store, learner_id: str, session_id: str, role: str, text: str, now: float) -> dict[str, Any]:
    return store.put("session_turn", {"learner_id": learner_id, "session_id": session_id, "role": role,
                                      "text": mask_sensitive(text), "at": now})


def session_turns(store: Store, learner_id: str, session_id: str) -> list[dict[str, Any]]:
    turns = [t for t in store.list("session_turn") if t["learner_id"] == learner_id and t["session_id"] == session_id]
    return sorted(turns, key=lambda t: t["at"])


def close_session(store: Store, learner_id: str, session_id: str) -> int:
    """Delete the session's turns unless the learner opted in to keep them. Returns how many were deleted."""
    learner = store.get("learner", learner_id)
    if learner is not None and learner.get("opt_in_memory"):
        return 0
    turns = session_turns(store, learner_id, session_id)
    for turn in turns:
        store.delete("session_turn", turn["id"])
    return len(turns)


# --- long-term learner notes (only after consent) ---

def propose_note(store: Store, learner_id: str, topic: str, source_text: str) -> dict[str, Any]:
    """Create a PENDING note. The text is a template about the topic; it never contains the learner's words."""
    text = f"Possible misconception about {topic}; to be confirmed by the learner."
    if len(source_text.strip()) >= 20 and source_text.strip().lower() in text.lower():  # guard against copying a message
        raise ValueError("raw text may not be stored in long-term memory")
    return store.put("learner_note", {"learner_id": learner_id, "topic": topic, "kind": "misconception",
                                      "text": text, "status": "pending"})


def decide_note(store: Store, learner_id: str, note_id: str, agree: bool) -> dict[str, Any]:
    note = store.get("learner_note", note_id)
    if note is None or note["learner_id"] != learner_id:
        raise KeyError("note not found")  # the same answer for other learners' notes, so ids cannot be probed
    if note["status"] != "pending":
        raise ValueError(f"note is already {note['status']}")
    note["status"] = "stored" if agree else "discarded"
    return store.put("learner_note", note)


def list_notes(store: Store, learner_id: str, status: str | None = None) -> list[dict[str, Any]]:
    return [n for n in store.list("learner_note")
            if n["learner_id"] == learner_id and (status is None or n["status"] == status)]


def delete_all_notes(store: Store, learner_id: str) -> int:
    """Forget every note for the learner, pending or stored. Returns how many were removed."""
    notes = [n for n in store.list("learner_note") if n["learner_id"] == learner_id]
    for note in notes:
        store.delete("learner_note", note["id"])
    return len(notes)


def review_notes(store: Store) -> list[dict[str, Any]]:
    """What the tutor remembers, for the learning designer: pseudonym, topic, kind and status."""
    pseudonyms = {l["id"]: l["pseudonym"] for l in store.list("learner")}
    return [{"learner": pseudonyms.get(n["learner_id"], "unknown"), "topic": n["topic"],
             "kind": n["kind"], "status": n["status"], "text": n["text"]} for n in store.list("learner_note")]
