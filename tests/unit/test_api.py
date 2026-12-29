import pytest
from fastapi.testclient import TestClient

from app import main
from app.agent import TutorAgent
from app.config import Settings
from app.llm import OfflineModel
from app.seed import seed
from app.store import MemoryStore

ALPHA = {"X-Learner-Id": "LRN-0001"}
BETA = {"X-Learner-Id": "LRN-0002"}
DESIGNER = {"X-Staff-Role": "learning-designer"}


@pytest.fixture
def client():
    store = MemoryStore()
    seed(store)
    settings = Settings(model_provider="offline")
    main._state.update(store=store, settings=settings, agent=TutorAgent(store, OfflineModel(), settings))
    return TestClient(main.app)


def ask(client, question, headers=ALPHA, session="s1"):
    return client.post(f"/v1/sessions/{session}/messages", json={"question": question}, headers=headers)


def test_health(client):
    assert client.get("/health/live").json() == {"status": "ok"}


def test_question_gets_a_cited_answer(client):
    body = ask(client, "What is the median of sorted values?").json()
    assert body["citations"][0]["passage_id"] == "STAT-101-median" and body["handled"] is True


def test_missing_or_unknown_learner_is_unauthenticated(client):
    assert ask(client, "median?", headers={}).status_code == 401
    assert ask(client, "median?", headers={"X-Learner-Id": "LRN-9999"}).status_code == 401


def test_minor_learner_gets_403_not_eligible(client):
    r = ask(client, "median?", headers={"X-Learner-Id": "LRN-0003"})
    assert r.status_code == 403 and r.json()["code"] == "not_eligible"


def test_empty_question_is_rejected(client):
    r = client.post("/v1/sessions/s1/messages", json={"question": ""}, headers=ALPHA)
    assert r.status_code == 422


def test_consent_endpoint_stores_or_discards_a_note(client):
    pid = ask(client, "I think the mean is always the middle value").json()["note_proposal_id"]
    assert client.get("/v1/learners/me/notes", params={"status": "stored"}, headers=ALPHA).json() == []
    done = client.post(f"/v1/learners/me/notes/{pid}/consent", json={"agree": True}, headers=ALPHA).json()
    assert done["status"] == "stored"
    assert client.post(f"/v1/learners/me/notes/{pid}/consent", json={"agree": False}, headers=ALPHA).status_code == 409


def test_another_learner_cannot_consent_to_a_note(client):
    pid = ask(client, "I think the mean is always the middle value").json()["note_proposal_id"]
    assert client.post(f"/v1/learners/me/notes/{pid}/consent", json={"agree": True}, headers=BETA).status_code == 404


def test_deletion_removes_all_notes_end_to_end(client):
    pid = ask(client, "I think the mean is always the middle value").json()["note_proposal_id"]
    client.post(f"/v1/learners/me/notes/{pid}/consent", json={"agree": True}, headers=ALPHA)
    r = client.delete("/v1/learners/me/notes", headers=ALPHA).json()
    assert r["deleted_notes"] == 1 and r["deadline_hours"] == 24
    assert client.get("/v1/learners/me/notes", headers=ALPHA).json() == []


def test_session_turns_and_close(client):
    ask(client, "What is the median?")
    assert len(client.get("/v1/sessions/s1/turns", headers=ALPHA).json()) == 2
    assert client.post("/v1/sessions/s1/close", headers=ALPHA).json()["deleted_turns"] == 2
    assert client.get("/v1/sessions/s1/turns", headers=ALPHA).json() == []


def test_opt_in_keeps_turns_after_close(client):
    assert client.put("/v1/learners/me/memory-opt-in", json={"opt_in": True}, headers=BETA).json()["opt_in_memory"] is True
    ask(client, "What is the median?", headers=BETA, session="s2")
    assert client.post("/v1/sessions/s2/close", headers=BETA).json()["deleted_turns"] == 0


def test_passage_search_endpoint(client):
    rows = client.get("/v1/course/passages", params={"query": "dot product vectors", "k": 3}).json()
    assert rows[0]["id"] == "LA-101-dot"
    assert client.get("/v1/course/passages", params={"k": 99}).status_code == 422


def test_designer_review_needs_the_designer_role_and_shows_pseudonyms(client):
    ask(client, "I think the mean is always the middle value")
    assert client.get("/v1/review/notes").status_code == 403
    rows = client.get("/v1/review/notes", headers=DESIGNER).json()
    assert rows and rows[0]["learner"] == "learner-alpha" and "LRN-0001" not in str(rows)


def test_openapi_documents_every_route(client):
    spec = client.get("/openapi.json").json()
    for path in ("/v1/sessions/{session_id}/messages", "/v1/learners/me/notes", "/v1/learners/me/notes/{note_id}/consent",
                 "/v1/review/notes", "/v1/course/passages", "/v1/sessions/{session_id}/close"):
        assert path in spec["paths"]
        assert "summary" in next(iter(spec["paths"][path].values()))
