"""Asking instead of guessing: which database, and ranked by what. Made-up data only."""
import sqlite3

import pytest

from app.nlp import schema_picker
from app.nlp.vague_check import check_vague
from app.sql import pipeline

SHOP = """
CREATE TABLE sales (sale_id INTEGER PRIMARY KEY, city TEXT, price REAL, sold_date DATE,
    shopper_id INTEGER REFERENCES shoppers(shopper_id));
CREATE TABLE shoppers (shopper_id INTEGER PRIMARY KEY, nickname TEXT, loyalty_points INTEGER);
INSERT INTO shoppers VALUES (1, 'Bo', 3);
INSERT INTO sales VALUES (1, 'Lisbon', 9.5, '2024-01-01', 1);
"""
FARM = """
CREATE TABLE sales (id INTEGER PRIMARY KEY, town TEXT, amount REAL, sale_date DATE);
INSERT INTO sales VALUES (1, 'Lisbon', 4.0, '2024-02-01');
"""


@pytest.fixture
def two_sources(temp_data, monkeypatch):
    from app.sources import registry

    for name, script in (("shop", SHOP), ("farm", FARM)):
        conn = sqlite3.connect(temp_data / f"{name}.db")
        conn.executescript(script)
        conn.close()
        registry.add_source(str(temp_data / f"{name}.db"))
    monkeypatch.setattr(pipeline, "SOURCES", registry.SOURCES)

    def no_model(*args):
        raise AssertionError("no model call is expected")

    monkeypatch.setattr(schema_picker, "ask_json", no_model)
    monkeypatch.setattr(pipeline, "generate", no_model)
    return registry.SOURCES


@pytest.mark.parametrize("question", [
    "How many sales are there?",  # both have the table
    "total revenue by month",  # no name matches, both have money and dates
    "what happened in Lisbon",  # the value is in both
])
def test_two_plausible_sources_are_asked(two_sources, question):
    result = pipeline.answer_text(question)
    assert result["action"] == "clarify", result
    assert sorted(result["options"]) == ["farm", "shop"]
    assert result["message"].startswith("Which data do you mean: ")
    assert "shop (" in result["message"] and "farm (sales)" in result["message"]


def test_naming_the_source_answers_the_question(two_sources):
    pick = schema_picker.pick_schema("How many sales are there in farm?", two_sources.values())
    assert pick.source.name == "farm" and not pick.choices
    source, rest = schema_picker.named_source("total sales from the shop data", two_sources.values())
    assert (source.name, rest) == ("shop", "total sales")


def test_source_matching_more_of_the_words_wins(two_sources):
    pick = schema_picker.pick_schema("sales by shopper nickname", two_sources.values())
    assert pick.source.name == "shop" and not pick.choices


def test_clear_winner_is_not_asked(two_sources):
    pick = schema_picker.pick_schema("List shoppers by nickname", two_sources.values())
    assert pick.source.name == "shop" and not pick.choices


@pytest.mark.parametrize("question", [
    "top shoppers", "Show me the best 5 shoppers", "who are our biggest shoppers",
    "the most important shoppers", "leading shoppers",
])
def test_vague_ranking_always_asks(two_sources, question):
    result = pipeline.answer_text(question)
    assert result["action"] == "clarify"
    assert result["options"] == ["total price", "number of sales", "loyalty point"]
    assert result["message"].startswith("Ranked by what: ")


@pytest.mark.parametrize("question", [
    "top shoppers by loyalty points", "top shoppers by revenue", "best selling sales",
    "how many shoppers are there", "top 5 sales by price", "what is the best day",
])
def test_clear_rankings_are_not_asked(two_sources, question):
    assert check_vague(question, two_sources.values()) is None


def test_misspelled_size_columns_are_not_offered():
    from app.nlp.vague_check import measure_columns

    columns = [{"name": n, "type": "INTEGER"} for n in ("box_lenght", "longtitude", "points")]
    info = {"columns": columns, "primary_key": [], "foreign_keys": []}
    assert measure_columns(info) == ["points"]
