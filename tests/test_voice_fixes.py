"""The problems found in the spoken test, reproduced on made-up databases."""
import sqlite3

import pytest

from app.nlp import entities, schema_picker
from app.nlp.corrector import Dictionary, correct
from app.session import dialogue, followup, store
from app.sql import pipeline, summarizer
from app.sql.llm import Reply
from app.sql.spoken import acceptable, written_period
from made_up import MARKET, build, fake_model

# a record shop with invoices, and a parcel firm that has none but has a town called Cassia
RECORDS = """
CREATE TABLE singers (singer_id INTEGER PRIMARY KEY, singer_name TEXT);
CREATE TABLE songs (song_id INTEGER PRIMARY KEY, title TEXT,
    singer_id INTEGER REFERENCES singers(singer_id));
CREATE TABLE invoices (invoice_id INTEGER PRIMARY KEY, bill_town TEXT, total REAL);
INSERT INTO singers VALUES (1, 'Os Lanternas Do Farol'), (2, 'Gazia Eller');
INSERT INTO songs VALUES (1, 'Mare', 1);
INSERT INTO invoices VALUES (1, 'Brookfield', 3.5);
"""
PARCELS = """
CREATE TABLE clients (client_id INTEGER PRIMARY KEY, town TEXT);
CREATE TABLE shipments (shipment_id INTEGER PRIMARY KEY,
    client_id INTEGER REFERENCES clients(client_id), weight REAL, sent_on DATE);
INSERT INTO clients VALUES (1, 'cassia'), (2, 'Brookfield'), (3, 'sao jose');
INSERT INTO shipments VALUES (1, 1, 2.0, '2024-01-01');
"""
COUNT = "SELECT count(*) FROM invoices"


@pytest.fixture
def shops(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, records=RECORDS, parcels=PARCELS)


# ---- 3 and 6: routing by the thing named
@pytest.mark.parametrize("question,source", [
    ("how many invoices were billed to sao jose", "records"),  # a town only parcels has
    ("how many songs does cassia have", "records"),  # the town must not win
    ("how many shipments went to Brookfield", "parcels"),
])
def test_a_table_word_beats_a_value(shops, question, source):
    pick = schema_picker.pick_schema(question, shops.values())
    assert pick.source.name == source and not pick.choices


def test_a_surname_is_not_mistaken_for_a_table(shops):
    """"eller" is one letter from "seller"; only exact table words decide."""
    sellers = {"tables": {"sellers": {"columns": []}}}
    songs = {"tables": {"songs": {"columns": []}}}
    both = [type("S", (), {"id": n, "profile": p})() for n, p in (("a", sellers), ("b", songs))]
    assert entities.owner("how many songs does eller have", both).id == "b"


def test_a_database_without_the_thing_is_not_asked_to_count_it(shops, monkeypatch):
    calls = fake_model(monkeypatch, COUNT)
    result = pipeline.answer_text("how many invoices are there in parcels")
    assert result["action"] == "error" and calls == []
    assert result["message"] == "parcels has no data about invoices. records does."


def test_a_forced_source_is_corrected(shops, monkeypatch):
    fake_model(monkeypatch, COUNT)
    result = pipeline.answer_text("how many invoices are there", source=shops["parcels"])
    assert (result["action"], result["source"]) == ("sql", "records")


def test_a_follow_up_moves_to_the_database_that_has_the_thing(shops):
    previous = {"source": "records"}
    assert followup.stay_on("and how many shipments", previous, shops) is None
    assert followup.stay_on("only for Brookfield", previous, shops).name == "records"


def test_words_nobody_has_do_not_block(shops):
    assert entities.missing_noun("how many people are there", shops["parcels"],
                                 list(shops.values())) is None


# ---- 1: one question, then assume and say so
def test_after_one_question_the_model_may_not_ask_again(shops, monkeypatch):
    ask = {"action": "clarify", "question": "Which?", "options": ["by town", "by total"]}
    done = {"action": "sql", "sql": COUNT, "assumption": "I counted every invoice."}
    calls = fake_model(monkeypatch, ask, ask, done)
    assert dialogue.answer("invoices summary in records", "s")["action"] == "clarify"
    result = dialogue.answer("by town", "s")
    assert result["action"] == "sql" and len(calls) == 3
    assert "may not ask" in result["attempts"][0]["error"]
    assert result["assumption"] == "I counted every invoice."
    assert store.get("s").pending is None
    spoken = summarizer.summarize("invoices summary (by town)", result)
    assert spoken.endswith("I counted every invoice.")


def test_a_model_that_insists_ends_in_an_error_not_a_question(shops, monkeypatch):
    ask = {"action": "clarify", "question": "Which?", "options": ["a", "b"]}
    fake_model(monkeypatch, ask)
    dialogue.answer("invoices summary in records", "s")
    assert dialogue.answer("a", "s")["action"] == "error"


def test_a_second_unsure_word_is_assumed(shops, monkeypatch):
    fake_model(monkeypatch, COUNT)
    unsure = [{"heard": "brokfield", "options": ["brookfield", "cassia"]},
              {"heard": "kasia", "options": ["cassia", "sao jose"]}]
    first = dialogue.answer("invoices for brokfield and kasia in records", "s", ambiguous=unsure)
    assert first["clarify_kind"] == "value"
    result = dialogue.answer("brookfield", "s")
    assert result["action"] == "sql"
    assert result["assumption"] == "I read kasia as cassia."


def test_a_rephrased_value_is_used(shops, monkeypatch):
    calls = fake_model(monkeypatch, COUNT)
    unsure = [{"heard": "brokfeld", "options": ["cassia", "sao jose"]}]
    dialogue.answer("invoices for brokfeld in records", "s", ambiguous=unsure)
    result = dialogue.answer("no, brookfield", "s")
    assert result["action"] == "sql" and "Brookfield" in calls[0]["question"]


def test_an_unmatched_metric_answer_takes_the_first_option(shops, monkeypatch):
    fake_model(monkeypatch, COUNT)
    options = dialogue.answer("top invoices in records", "s")["options"]
    result = dialogue.answer("hmm dunno", "s")
    assert result["action"] == "sql"
    assert result["assumption"] == f"I ranked by {options[0]}."


# ---- 2: only close and relevant options
def words_for(*towns, other=()):
    profile = {
        "tables": {
            "shipments": {"columns": [], "primary_key": [], "foreign_keys": []},
            "songs": {"columns": [], "primary_key": [], "foreign_keys": []},
        },
        "values": {**{t: ["shipments.town"] for t in towns}, **{s: ["songs.title"] for s in other}},
    }
    return Dictionary([profile])


def test_distant_values_are_not_offered():
    result = correct("shipments to prato", words_for("porto", "prado", "plata"), [])
    for item in result["ambiguous"]:
        assert "plata" not in item["options"]
    far = correct("shipments to tribute", words_for("toronto", "trieste"), [])
    assert far["ambiguous"] == [] and far["corrections"] == []


def test_values_from_unrelated_columns_are_ignored():
    words = words_for("lorena", other=("louvina",))
    result = correct("shipments to lorina", words, [])
    assert [c["corrected"] for c in result["corrections"]] == ["lorena"]
    assert correct("songs called lorina", words, [])["corrections"] == []


# ---- 5: partial names and leading articles
@pytest.mark.parametrize("heard", [
    "lanternas do farol", "Lanternas", "os lanternas do farol", "lanternas do farul",
])
def test_partial_names_find_the_stored_value(shops, heard):
    words = Dictionary([s.profile for s in shops.values()])
    fixed = correct(f"songs by {heard}", words, list(shops))
    value = (fixed["corrections"][0]["value"] if fixed["corrections"]
             else fixed["corrected_text"])
    assert "Os Lanternas Do Farol" in value, fixed


def test_typed_partial_names_are_hinted(shops):
    pick = schema_picker.pick_schema("songs by lanternas do farol", shops.values())
    assert '"Os Lanternas Do Farol" is a value of singers.singer_name' in pick.schema_text


def test_a_cut_phrase_is_not_a_partial_name():
    words = Dictionary([{"values": {"rio de janeiro": ["a.b"]}, "tables": {}}])
    result = correct("people in rio de janero", words, [])
    assert result["corrected_text"] == "people in rio de janeiro"


# ---- 4: plain counts count real entities once
@pytest.fixture
def market(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, market=MARKET)["market"]


def test_how_many_buyers_counts_people(market, monkeypatch):
    calls = fake_model(monkeypatch, "SELECT count(*) FROM buyers",
                       "SELECT count(DISTINCT person_id) FROM buyers")
    result = pipeline.answer_text("how many buyers are there")
    assert result["rows"] == [[2]] and len(calls) == 2
    assert calls[1]["question"] == "how many buyers are there"
    assert "COUNT(DISTINCT buyers.person_id)" in result["attempts"][0]["error"]
    assert result["assumption"] == "I counted each buyer once, by person id."
    assert result["message"].endswith(result["assumption"])
    assert summarizer.summarize("how many buyers are there", result) == (
        "Buyers: 2. I counted each buyer once, by person id.")


def test_other_counts_are_left_alone(market, monkeypatch):
    calls = fake_model(monkeypatch, "SELECT count(*) FROM purchases")
    result = pipeline.answer_text("how many purchases are there")
    assert len(calls) == 1 and result["assumption"] == ""


def test_the_note_covers_plain_counts(market):
    text = schema_picker.pick_schema("how many buyers", [market]).schema_text
    assert '"How many buyers" is COUNT(DISTINCT buyers.person_id).' in text


# ---- 7: garbled sentences
@pytest.mark.parametrize("sentence", [
    "How many songs are there: 5.",
    "The peak was in 2017-11 with 9.",
    "Customer 09033cfedb9bab5c54a33f339fd94ad0 leads.",
    "Compare totals shows the total invoice amount for east and west is 5.",
    " ".join(["word"] * 41),
    "Did you mean something else?",
])
def test_garbled_sentences_are_rejected(sentence):
    assert not acceptable(sentence, "compare the total invoice amount for east and west")


def test_a_normal_sentence_passes():
    assert acceptable("East leads with 1.26 million, ahead of West.", "total sales by region")
    assert written_period("2017-11") == "November 2017"
    assert written_period("2017-11-05T00:00:00") == "5 November 2017"


@pytest.mark.parametrize("question", [
    "How many albums does Iron Maiden have?", "How many orders came from the north?",
])
def test_questions_that_do_not_make_a_topic(question):
    assert summarizer.summarize(question, {
        "action": "sql", "columns": ["n"], "rows": [[21]], "sql": "SELECT 1"}) == "The answer is 21."


def test_a_bad_model_sentence_falls_back_to_the_template(monkeypatch):
    monkeypatch.setattr(summarizer, "ask_json",
                        lambda *a: Reply({"summary": "The top month is 2017-11."}, "fake", 0.0))
    result = {"action": "sql", "columns": ["month", "total"],
              "rows": [["2017-10", 5], ["2017-11", 9]], "sql": "SELECT 1"}
    assert summarizer.summarize("total by month", result) == (
        "I found 2 results. The highest is November 2017 with 9.")


def test_the_made_up_databases_are_valid():
    for script in (RECORDS, PARCELS):
        sqlite3.connect(":memory:").executescript(script)
