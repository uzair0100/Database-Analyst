"""Follow-ups modify the previous query on the same source. Made-up data only."""
import pytest

from app.session import dialogue, followup, store
from app.sql import generator
from made_up import CLUB, MARKET, build, fake_model

FIRST = "SELECT sum(price) FROM purchases"
EDIT = {"action": "sql", "sql": FIRST + " WHERE bought_on >= '2023-01-01'",
        "edit_of_previous": True}


@pytest.fixture
def sources(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, market=MARKET, club=CLUB)


def start(monkeypatch, *replies):
    calls = fake_model(monkeypatch, FIRST, *replies)
    dialogue.answer("total price of purchases in market", "s")
    return calls


@pytest.mark.parametrize("question", [
    "now break it down by month", "same for last year", "only for Porto",
    "show the top 5 instead", "what about visits?", "same for Lisbon",
])
def test_recognised_as_follow_up(question):
    assert followup.is_follow_up(question)


@pytest.mark.parametrize("question", ["how many buyers are there", "show me the top buyer"])
def test_standalone_questions_are_not(question):
    assert not followup.is_follow_up(question)


def test_the_model_gets_the_previous_question_and_sql(sources, monkeypatch):
    calls = start(monkeypatch, EDIT)
    result = dialogue.answer("now only for 2023", "s")
    context = calls[1]["context"]
    assert context["context"] == "total price of purchases" and "sum(price)" in context["sql"].lower()
    assert "purchases(" in calls[1]["schema"]
    assert result["follow_up"] is True and result["source"] == "market"


def test_a_value_found_in_both_databases_stays_on_the_previous_one(sources, monkeypatch):
    start(monkeypatch, EDIT, EDIT)
    dialogue.answer("now only for 2023", "s")
    result = dialogue.answer("same for Lisbon", "s")
    assert (result["action"], result["source"]) == ("sql", "market")
    assert store.get("s").turns[-1]["context"].endswith("; then: same for Lisbon")


def test_top_n_follow_up_is_not_asked_for_a_metric(sources, monkeypatch):
    start(monkeypatch, EDIT)
    assert dialogue.answer("show the top 5 buyers instead", "s")["action"] == "sql"


def test_naming_or_matching_another_source_moves_there(sources, monkeypatch):
    calls = start(monkeypatch, "SELECT count(*) FROM visits")
    result = dialogue.answer("what about visits?", "s")
    assert result["source"] == "club"
    assert calls[1]["context"] is None and result["follow_up"] is False


def test_unrelated_reply_is_not_marked_as_follow_up(sources, monkeypatch):
    start(monkeypatch, "SELECT count(*) FROM buyers")
    result = dialogue.answer("how many buyers are there in market", "s")
    assert result["action"] == "sql" and result["follow_up"] is False


def test_prompt_rules_appear_only_when_needed():
    context = {"context": "total", "sql": "SELECT 1"}
    system, user = generator.build_prompts("same for last year", "sqlite", "s", None, context)
    assert "edit_of_previous" in system and "Previous SQL: SELECT 1" in user
    assert "never the real calendar" in system
    system, user = generator.build_prompts("total price", "sqlite", "s")
    assert "edit_of_previous" not in system and "calendar" not in system
