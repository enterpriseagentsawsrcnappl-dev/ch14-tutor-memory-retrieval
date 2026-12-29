from app.agent import NOT_COVERED, TutorAgent
from app.config import Settings
from app.llm import OfflineModel
from app.seed import LABELLED_QUESTIONS, OUT_OF_COURSE
from app.tools import list_notes, search_passages


def test_retrieval_recall_at_5_is_at_least_0_8_on_60_labelled_questions(store):
    hits = 0
    for question, expected in LABELLED_QUESTIONS:
        ids = [p["id"] for p in search_passages(store, question, k=5)]
        hits += expected in ids
    assert hits / len(LABELLED_QUESTIONS) >= 0.8


def test_answers_cite_the_course_passage_used(agent):
    reply = agent.handle("LRN-0001", "s1", "How do I find the average of a set of numbers?")
    assert reply.handled and reply.reason == "answered from course passages"
    assert reply.citations[0]["passage_id"] == "STAT-101-mean"
    assert "[STAT-101-mean]" in reply.answer


def test_out_of_course_question_is_not_guessed(agent):
    reply = agent.handle("LRN-0001", "s1", OUT_OF_COURSE)
    assert reply.answer == NOT_COVERED and reply.citations == []


def test_note_is_stored_only_after_the_learner_agrees(agent, store):
    reply = agent.handle("LRN-0001", "s2", "I think the mean is always the middle value")
    assert reply.note_proposal_id is not None
    assert list_notes(store, "LRN-0001", status="stored") == []
    from app.tools import decide_note
    decide_note(store, "LRN-0001", reply.note_proposal_id, agree=True)
    assert len(list_notes(store, "LRN-0001", status="stored")) == 1


def test_no_note_is_proposed_for_a_plain_question(agent, store):
    agent.handle("LRN-0001", "s3", "What is the median of sorted values?")
    assert list_notes(store, "LRN-0001") == []


def test_minor_learner_is_refused_and_nothing_is_stored(agent, store):
    reply = agent.handle("LRN-0003", "s4", "I think the mean is always the middle value")
    assert not reply.handled and reply.reason == "not eligible"
    assert reply.citations == [] and store.list("session_turn") == []


def test_unknown_learner_is_refused(agent):
    reply = agent.handle("LRN-9999", "s5", "What is the median?")
    assert not reply.handled and reply.reason == "not authenticated"


def test_stored_note_on_a_topic_is_mentioned_in_the_answer(agent, store):
    reply = agent.handle("LRN-0001", "s6", "I think the average is always the same as the mean")
    from app.tools import decide_note
    decide_note(store, "LRN-0001", reply.note_proposal_id, agree=True)
    again = agent.handle("LRN-0001", "s7", "How do I find the average of a set of numbers?")
    assert "saved note" in again.answer and "memory:note_used" in again.trace


def test_no_raw_transcript_is_found_in_long_term_storage(agent, store):
    secret = "my secret phrase zebra-lantern-42 is about the mean"
    reply = agent.handle("LRN-0001", "s8", "I think " + secret)
    from app.tools import decide_note
    decide_note(store, "LRN-0001", reply.note_proposal_id, agree=True)
    long_term = str([r for r in store.list("learner_note")]) + str(store.list("learner"))
    assert "zebra-lantern-42" not in long_term and "secret phrase" not in long_term


def test_session_turns_hold_masked_text(agent, store):
    agent.handle("LRN-0001", "s9", "How do I find the mean? mail jane@example.test")
    assert all("jane@example.test" not in t["text"] for t in store.list("session_turn"))


def test_agent_only_uses_the_passage_store_for_answers(store, settings, clock):
    class Recorder(OfflineModel):
        seen: list = []

        def answer(self, question, passages):
            self.seen.append([p["id"] for p in passages])
            return super().answer(question, passages)

    model = Recorder()
    TutorAgent(store, model, Settings(), clock=clock).handle("LRN-0002", "s10", "What is the median?")
    assert model.seen and model.seen[0][0] == "STAT-101-median"
