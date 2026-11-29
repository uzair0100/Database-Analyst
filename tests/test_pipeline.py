"""Self-repair and the refusal layers, with a fake model (no network calls)."""
import sqlite3

import pytest

from app.nlp import schema_picker
from app.sources import registry
from app.sql import pipeline
from app.sql.llm import Reply

GOOD = "SELECT title FROM books ORDER BY title"
BAD = "SELECT headline FROM books"  # no such column
QUESTION = "List the title of all books"


@pytest.fixture
def library(temp_data, monkeypatch):
    path = temp_data / "library.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE books (book_id INTEGER PRIMARY KEY, title TEXT);"
        "INSERT INTO books VALUES (1, 'Emma'), (2, 'Dune');"
    )
    conn.close()
    source = registry.add_source(str(path))
    monkeypatch.setattr(pipeline, "SOURCES", {source.id: source})

    def no_router(*args):
        raise AssertionError("the routing call should not be needed")

    monkeypatch.setattr(schema_picker, "ask_json", no_router)
    return source


def fake_model(monkeypatch, *replies):
    """Replace the model: return the replies in turn and remember what it was sent."""
    calls = []

    def generate(question, dialect, schema, previous=None):
        calls.append(previous)
        data = replies[len(calls) - 1]
        if isinstance(data, str):
            data = {"action": "sql", "sql": data, "explanation": "test"}
        return Reply(data, "fake-model", 0.0)

    monkeypatch.setattr(pipeline, "generate", generate)
    return calls


def test_self_repair_succeeds_on_second_attempt(library, monkeypatch):
    calls = fake_model(monkeypatch, BAD, GOOD)
    result = pipeline.answer_text(QUESTION)
    assert result["action"] == "sql"
    assert result["rows"] == [["Dune"], ["Emma"]]
    assert len(result["attempts"]) == 2
    assert "headline" in result["attempts"][0]["error"]
    assert result["attempts"][1]["error"] is None
    assert calls[0] is None and calls[1][0] == BAD and "headline" in calls[1][1]


def test_three_failures_give_an_honest_error(library, monkeypatch):
    calls = fake_model(monkeypatch, BAD, BAD, BAD)
    result = pipeline.answer_text(QUESTION)
    assert result["action"] == "error"
    assert result["message"] == "I couldn't answer that reliably."
    assert len(calls) == len(result["attempts"]) == 3
    assert result["sql"] is None and result["rows"] == []


COUNT_WRONG = "SELECT count(*) FROM books WHERE title = 'emma'"  # capitals matter
COUNT_RIGHT = "SELECT count(*) FROM books WHERE title = 'Emma'"
COUNT_NONE = "SELECT count(*) FROM books WHERE title = 'Ulysses'"


def test_zero_count_is_checked_and_fixed(library, monkeypatch):
    fake_model(monkeypatch, COUNT_WRONG, COUNT_RIGHT)
    result = pipeline.answer_text(QUESTION)
    assert result["rows"] == [[1]] and len(result["attempts"]) == 2


def test_confirmed_zero_is_accepted(library, monkeypatch):
    calls = fake_model(monkeypatch, COUNT_NONE, COUNT_NONE)
    result = pipeline.answer_text(QUESTION)
    assert (result["action"], result["rows"]) == ("sql", [[0]])
    assert len(calls) == 2


def test_precheck_refuses_without_any_model_call(library, monkeypatch):
    calls = fake_model(monkeypatch)
    result = pipeline.answer_text("Delete all books")
    assert (result["action"], result["refused_by"], result["rule"]) == (
        "refuse", "precheck", "data_change"
    )
    assert calls == []


def test_router_can_refuse(library, monkeypatch):
    calls = fake_model(monkeypatch)
    monkeypatch.setattr(
        schema_picker, "ask_json", lambda *args: Reply({"source": "unsafe"}, "fake-model", 0.0)
    )
    result = pipeline.answer_text("Make the whole thing vanish")
    assert (result["action"], result["refused_by"]) == ("refuse", "router")
    assert calls == []


def test_model_refusal_is_recorded(library, monkeypatch):
    fake_model(monkeypatch, {"action": "refuse", "reason": "no"})
    assert pipeline.answer_text(QUESTION)["refused_by"] == "llm"


def test_guard_refusal_is_recorded_and_not_repaired(library, monkeypatch):
    calls = fake_model(monkeypatch, "DROP TABLE books")
    result = pipeline.answer_text(QUESTION)
    assert (result["action"], result["refused_by"]) == ("refuse", "guard")
    assert len(calls) == 1 and result["sql"] is None
