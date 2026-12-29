import pytest

from app.seed import LABELLED_QUESTIONS, PASSAGES
from app.store import MemoryStore
from app.tools import (
    close_session, decide_note, delete_all_notes, list_notes, mask_sensitive, propose_note, remember_session_turn,
    review_notes, search_passages, session_turns, set_memory_opt_in,
)


def test_search_returns_the_matching_passage_first(store):
    hits = search_passages(store, "how do I find the average of numbers")
    assert hits[0]["id"] == "STAT-101-mean"


def test_search_returns_nothing_for_an_uncovered_topic(store):
    assert search_passages(store, "best recipe for lasagna") == []


def test_search_respects_k(store):
    assert len(search_passages(store, "numbers values", k=2)) <= 2


def test_contact_details_and_card_numbers_are_masked():
    masked = mask_sensitive("email jane@example.test card 4111 1111 1111 1111")
    assert "jane@example.test" not in masked and "4111 1111" not in masked


def test_session_turns_are_deleted_when_the_session_closes(store):
    remember_session_turn(store, "LRN-0001", "s1", "user", "what is a mean", now=1.0)
    remember_session_turn(store, "LRN-0001", "s1", "assistant", "the average", now=2.0)
    assert close_session(store, "LRN-0001", "s1") == 2
    assert session_turns(store, "LRN-0001", "s1") == []


def test_session_turns_are_kept_when_the_learner_opted_in(store):
    set_memory_opt_in(store, "LRN-0002", True)
    remember_session_turn(store, "LRN-0002", "s2", "user", "median question", now=1.0)
    assert close_session(store, "LRN-0002", "s2") == 0
    assert len(session_turns(store, "LRN-0002", "s2")) == 1


def test_opt_in_for_unknown_learner_is_an_error(store):
    with pytest.raises(KeyError):
        set_memory_opt_in(store, "LRN-9999", True)


def test_propose_note_is_pending_and_never_contains_the_learners_words(store):
    note = propose_note(store, "LRN-0001", "mean", "I think the mean always equals the median")
    assert note["status"] == "pending" and "I think" not in note["text"]
    assert list_notes(store, "LRN-0001", status="stored") == []


def test_propose_note_refuses_text_that_is_the_raw_message(store):
    with pytest.raises(ValueError):
        propose_note(store, "LRN-0001", "mean", "Possible misconception about mean; to be confirmed by the learner.")


def test_only_the_owner_can_decide_a_note(store):
    note = propose_note(store, "LRN-0001", "mean", "x")
    with pytest.raises(KeyError):
        decide_note(store, "LRN-0002", note["id"], agree=True)
    assert list_notes(store, "LRN-0001", status="pending")


def test_a_note_can_be_decided_once(store):
    note = propose_note(store, "LRN-0001", "mean", "x")
    decide_note(store, "LRN-0001", note["id"], agree=False)
    with pytest.raises(ValueError):
        decide_note(store, "LRN-0001", note["id"], agree=True)


def test_delete_all_notes_removes_pending_and_stored(store):
    a = propose_note(store, "LRN-0001", "mean", "x")
    propose_note(store, "LRN-0001", "median", "y")
    decide_note(store, "LRN-0001", a["id"], agree=True)
    assert delete_all_notes(store, "LRN-0001") == 2
    assert list_notes(store, "LRN-0001") == []


def test_review_shows_pseudonyms_not_learner_ids(store):
    propose_note(store, "LRN-0001", "mean", "x")
    rows = review_notes(store)
    assert rows[0]["learner"] == "learner-alpha" and "LRN-0001" not in str(rows)


def test_seed_has_sixty_labelled_questions_across_all_passages():
    assert len(LABELLED_QUESTIONS) == 60
    assert {pid for _, pid in LABELLED_QUESTIONS} == {p["id"] for p in PASSAGES}


def test_memory_store_delete_reports_missing_records():
    s = MemoryStore()
    assert s.delete("learner_note", "nope") is False
