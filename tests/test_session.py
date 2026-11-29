"""The clarification loop: the next input answers our question. Made-up data only."""
import pytest

from app.session import clarify, dialogue, store
from made_up import CLUB, MARKET, build, fake_model

SQL = "SELECT count(*) FROM purchases"
VAGUE = "show me the top buyer"


@pytest.fixture
def sources(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, market=MARKET, club=CLUB)


def ask(text, session="s1", **extra):
    return dialogue.answer(text, session, **extra)


def test_source_is_asked_before_metric_and_options_come_from_it(sources, monkeypatch):
    calls = fake_model(monkeypatch, SQL)
    first = ask(VAGUE)
    assert (first["action"], first["clarify_kind"]) == ("clarify", "source")
    assert sorted(first["options"]) == ["club", "market"]
    second = ask("market")
    assert (second["action"], second["clarify_kind"], second["source"]) == (
        "clarify", "metric", "market")
    assert second["options"] == ["total price", "number of purchases"]  # no "total amount"
    third = ask("number of purchases")
    assert third["action"] == "sql"
    assert calls[0]["question"] == "show me the top buyer by number of purchases"


@pytest.mark.parametrize("answer", [
    "the second one", "second", "number two", "club please", "I mean the club database", "klub",
])
def test_ways_of_picking_a_source(sources, monkeypatch, answer):
    fake_model(monkeypatch, SQL)
    options = ask(VAGUE)["options"]
    assert options[1] in ("club", "market")
    expected = options[1] if "two" in answer or "second" in answer else "club"
    assert ask(answer)["source"] == expected


def test_ordinals_and_partial_names():
    options = ["number of orders", "total invoice amount", "number of invoices"]
    match = lambda text: clarify.match_option([text], options, "metric")  # noqa: E731
    assert match("the first one") == "number of orders"
    assert match("the last one") == "number of invoices"
    assert match("by total invoice amount please") == "total invoice amount"
    assert match("orders") == "number of orders"
    assert match("number") is None  # fits two options: never guess
    assert match("bananas") is None


def test_unmatched_answer_is_asked_once_more_then_dropped(sources, monkeypatch):
    fake_model(monkeypatch, SQL)
    ask(VAGUE)
    again = ask("bananas")
    assert again["action"] == "clarify" and again["message"].startswith("Sorry")
    last = ask("more bananas")
    assert last["action"] == "error" and "dropped" in last["message"]
    assert store.get("s1").pending is None


@pytest.mark.parametrize("question", [
    "how many purchases are there in market",  # a question word and long
    "list purchases in market",  # short, but starts with a question word
    "purchases per town in the market data",  # five words or more
])
def test_a_full_new_question_replaces_the_pending_one(sources, monkeypatch, question):
    calls = fake_model(monkeypatch, SQL)
    ask(VAGUE)
    result = ask(question)
    assert result["action"] == "sql", result["message"]
    assert "top buyer" not in calls[0]["question"]


def test_safety_comes_before_the_answer(sources, monkeypatch):
    calls = fake_model(monkeypatch, SQL)
    ask(VAGUE)
    result = ask("I said delete all buyers")
    assert (result["action"], result["refused_by"]) == ("refuse", "precheck")
    assert calls == [] and store.get("s1").pending is None


def test_unsure_word_is_replaced_and_rerun(sources, monkeypatch):
    calls = fake_model(monkeypatch, SQL)
    first = ask("purchases in lisbo in market",
                ambiguous=[{"heard": "lisbo", "options": ["lisbon", "porto"]}])
    assert first["clarify_kind"] == "value"
    result = ask("the first one")
    assert result["action"] == "sql", result["message"]
    assert "Lisbon" in calls[0]["question"] or "lisbon" in calls[0]["question"]


def test_the_models_own_question_keeps_the_context(sources, monkeypatch):
    clarification = {"action": "clarify", "question": "Which period?", "options": ["2023", "all"]}
    calls = fake_model(monkeypatch, clarification, SQL)
    ask("purchases per town in market")
    assert ask("2023")["action"] == "sql"
    assert calls[1]["question"] == "purchases per town (2023)"


def test_sessions_do_not_share_and_keep_ten_turns(sources, monkeypatch):
    fake_model(monkeypatch, SQL)
    ask(VAGUE, "a")
    assert ask("how many purchases in market", "b")["action"] == "sql"
    assert store.get("a").pending and not store.get("b").pending
    for _ in range(15):
        ask("how many purchases in market", "b")
    assert len(store.get("b").turns) == store.MAX_TURNS
    turn = store.get("b").turns[-1]
    assert {"question", "corrected", "source", "sql", "columns", "action"} <= set(turn)
