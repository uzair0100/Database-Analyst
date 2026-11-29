"""The four flaws from the second spoken test, on made-up data."""
import pytest

from app.nlp.corrector import Dictionary, correct
from app.nlp.names import spelling_key, stored_spelling
from app.sql import pipeline, summarizer
from app.sql.llm import Reply
from app.sql.spoken import acceptable
from made_up import build, fake_model


def table(parent=None):
    keys = [{"column": "x", "table": parent, "target": "x", "inferred": False}] if parent else []
    return {"columns": [], "primary_key": [], "foreign_keys": keys}


# "cassia" is a town of one table and the first name of a singer in another
PROFILE = {
    "tables": {"clients": table(), "singers": table(), "songs": table("singers")},
    "values": {
        "cassia": ["clients.town"], "porto": ["clients.town"],
        "Cássia Eller": ["singers.singer_name"], "Marcos Valle": ["singers.singer_name"],
        "Os Lanternas Do Farol": ["singers.singer_name"],
    },
}


@pytest.fixture(scope="module")
def words():
    return Dictionary([PROFILE])


# ---- 1: an exact value in one column does not hide a longer one that fits
@pytest.mark.parametrize("heard", ["cassia, alla", "cassia eler"])
def test_the_longer_name_wins_when_the_question_is_about_songs(words, heard):
    result = correct(f"How many songs does {heard}, have?", words, [])
    assert result["corrected_text"] == "How many songs does cassia eller, have?"
    assert result["corrections"][0]["value"] == "Cássia Eller"


@pytest.mark.parametrize("question", [
    "how many clients are in cassia",  # the town fits a question about clients
    "how many clients in cassia alla",
    "how many songs does cassia have",  # no longer name was said
    "songs by cassia and porto",  # nothing close enough
    "what happened in cassia alla",  # no table named: leave the exact word alone
])
def test_the_exact_value_is_otherwise_kept(words, question):
    assert correct(question, words, [])["corrected_text"] == question


# ---- 2: no doubled words
@pytest.mark.parametrize("heard", [
    "OS lanternas do farul", "os Lanternas do Farol", "lanternas do farul", "os Lanternas",
])
def test_words_the_value_starts_with_are_not_repeated(words, heard):
    result = correct(f"songs by {heard} please", words, [])
    assert result["corrected_text"] == "songs by Os Lanternas Do Farol please", result


# ---- 3: spellings that differ only by accents
COUNTS = {
    "clients.town": {"sao bento": 90, "porto": 5},
    "areas.town": {"são bento": 900, "sao bento": 500},
}


def test_the_spelling_comes_from_the_fitting_column_with_most_rows():
    assert spelling_key("São Bento (areas.town)") == "sao bento"
    assert stored_spelling("SÃO BENTO", COUNTS) == "são bento"  # most rows anywhere
    only_clients = lambda column: column.startswith("clients.")  # noqa: E731
    assert stored_spelling("são bento", COUNTS, only_clients) == "sao bento"
    assert stored_spelling("nowhere", COUNTS) is None


TOWNS = """
CREATE TABLE clients (client_id INTEGER PRIMARY KEY, town TEXT);
INSERT INTO clients VALUES (1, 'sao bento'), (2, 'sao bento'), (3, 'são bento'), (4, 'porto');
"""
SQL = "SELECT count(*) FROM clients WHERE town = 'sao bento'"


@pytest.fixture
def towns(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, towns=TOWNS)


def ask_about(*options):
    return {"action": "clarify", "question": "Which town?", "options": list(options)}


def test_accent_only_options_are_not_asked(towns, monkeypatch):
    calls = fake_model(monkeypatch, ask_about("sao bento", "são bento", "Sao Bento (town)"), SQL)
    result = pipeline.answer_text("how many clients are in sao bento")
    assert result["action"] == "sql" and result["rows"] == [[2]], result["message"]
    assert len(calls) == 2
    assert "Use 'sao bento' exactly" in result["attempts"][0]["error"]


def test_different_values_are_still_asked_once_each(towns, monkeypatch):
    fake_model(monkeypatch, ask_about("sao bento", "são bento", "porto"))
    result = pipeline.answer_text("how many clients are in bento")
    assert (result["action"], result["options"]) == ("clarify", ["sao bento", "porto"])


# ---- 4: no talk about the machinery
@pytest.mark.parametrize("sentence", [
    "I used the correction in the prompt.", "According to the prompts, it is 5.",
    "The system found 5 rows.", "The SQL returns 5.", "The model counted 5.",
])
def test_sentences_about_the_machinery_are_rejected(sentence):
    assert not acceptable(sentence, "how many songs")


def test_a_model_summary_about_the_machinery_falls_back(monkeypatch):
    monkeypatch.setattr(summarizer, "ask_json", lambda *a: Reply(
        {"summary": "The SQL shows East leads."}, "fake", 0.0))
    result = {"action": "sql", "columns": ["shop", "total"], "rows": [["East", 2], ["West", 1]],
              "sql": "SELECT 1"}
    assert summarizer.summarize("total by shop", result) == (
        "I found 2 results. The highest is East with 2.")


@pytest.mark.parametrize("assumption,kept", [
    ("I read 'alla' as Eller based on the correction in the prompt.", ""),
    ("I counted every client.", "I counted every client."),
])
def test_the_models_assumption_is_checked_too(towns, monkeypatch, assumption, kept):
    fake_model(monkeypatch, {"action": "sql", "sql": SQL, "assumption": assumption})
    assert pipeline.answer_text("how many records about clients")["assumption"] == kept
