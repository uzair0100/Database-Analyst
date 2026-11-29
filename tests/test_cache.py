"""Asking again costs no model call; the router is skipped when one source clearly wins."""
import pytest

from app.nlp import schema_picker
from app.session import dialogue
from app.sql import cache, pipeline, summarizer
from app.sql.llm import Reply
from made_up import CLUB, MARKET, build, fake_model

SQL = "SELECT count(*) FROM purchases"


@pytest.fixture
def sources(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, market=MARKET, club=CLUB)


def test_the_same_question_is_answered_from_the_cache(sources, monkeypatch):
    calls = fake_model(monkeypatch, SQL)
    first = pipeline.answer_text("How many purchases are there?")
    second = pipeline.answer_text("how many   purchases are there")
    assert len(calls) == 1 and (first["cached"], second["cached"]) == (False, True)
    assert second["rows"] == first["rows"] and second["model"] == "fake-model"
    assert second["timings"]["llm"] == 0


def test_re_asking_in_a_conversation_is_free(sources, monkeypatch):
    calls = fake_model(monkeypatch, SQL)
    for _ in range(3):
        result = dialogue.answer("how many purchases in market", "s")
    assert len(calls) == 1 and result["cached"]


def test_a_follow_up_depends_on_the_previous_query(sources, monkeypatch):
    calls = fake_model(monkeypatch, SQL, {"action": "sql", "sql": SQL, "edit_of_previous": True},
                       "SELECT count(DISTINCT person_id) FROM buyers", SQL)
    dialogue.answer("how many purchases in market", "a")
    dialogue.answer("only for Lisbon", "a")
    dialogue.answer("how many buyers in market", "b")
    dialogue.answer("only for Lisbon", "b")  # same words, other previous query
    assert len(calls) == 4


def test_failures_are_not_remembered(sources, monkeypatch):
    calls = fake_model(monkeypatch, "SELECT nothing FROM purchases")
    pipeline.answer_text("how many purchases are there")
    pipeline.answer_text("how many purchases are there")
    assert len(calls) == 6


def test_a_cached_reply_expires(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(cache.time, "monotonic", lambda: now[0])
    cache.put("k", "v")
    now[0] += cache.KEEP_SECONDS - 1
    assert cache.get("k") == "v"
    now[0] += 2
    assert cache.get("k") is None


def test_the_same_rows_are_summarised_once(monkeypatch):
    calls = []

    def ask(system, user):
        calls.append(user)
        return Reply({"summary": "East leads."}, "fake", 0.0)

    monkeypatch.setattr(summarizer, "ask_json", ask)
    result = {"action": "sql", "columns": ["shop", "total"], "rows": [["East", 2], ["West", 1]],
              "sql": "SELECT 1"}
    assert [summarizer.summarize("q", result) for _ in range(3)] == ["East leads."] * 3
    assert len(calls) == 1


@pytest.mark.parametrize("question", [
    "list nicknames",  # only one source has such a column
    "what is the price on average",
])
def test_a_clear_winner_needs_no_routing_call(sources, question):
    pick = schema_picker.pick_schema(question, sources.values())  # build() forbids routing
    assert pick.source is not None and not pick.choices


def test_the_routing_reply_is_remembered(sources, monkeypatch):
    calls = []

    def route(system, user):
        calls.append(user)
        return Reply({"source": "none"}, "fake", 1.0)

    monkeypatch.setattr(schema_picker, "ask_json", route)
    for _ in range(2):
        schema_picker.pick_schema("tell me about the weather", sources.values())
    assert len(calls) == 1
