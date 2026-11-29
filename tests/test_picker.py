"""The picker must work on a made-up database it has never seen (no network calls)."""
import sqlite3

import pytest

from app.nlp import schema_picker
from app.sources import registry

SCHEMA = """
CREATE TABLE keepers (keeper_id INTEGER PRIMARY KEY, keeperName TEXT);
CREATE TABLE enclosures (enclosure_id INTEGER PRIMARY KEY, zone TEXT);
CREATE TABLE animals (animal_id INTEGER PRIMARY KEY, species TEXT,
    enclosure_id INTEGER REFERENCES enclosures(enclosure_id),
    keeper_id INTEGER REFERENCES keepers(keeper_id));
CREATE TABLE ticket_sales (sale_id INTEGER PRIMARY KEY, price REAL, sold_on TEXT);
INSERT INTO keepers VALUES (1, 'Ana');
INSERT INTO enclosures VALUES (1, 'Rainforest');
INSERT INTO animals VALUES (1, 'Red Panda', 1, 1);
INSERT INTO ticket_sales VALUES (1, 9.5, '2024-01-01');
"""


@pytest.fixture
def zoo(temp_data, monkeypatch):
    path = temp_data / "zoo.db"
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.close()

    def no_llm(*args):
        raise AssertionError("the routing call should not be needed")

    monkeypatch.setattr(schema_picker, "ask_json", no_llm)
    return registry.add_source(str(path))


def test_profile_has_keys_and_values(zoo):
    animals = zoo.profile["tables"]["animals"]
    assert animals["primary_key"] == ["animal_id"]
    assert {k["table"] for k in animals["foreign_keys"]} == {"enclosures", "keepers"}
    assert zoo.profile["values"]["Red Panda"] == ["animals.species"]


def test_value_in_question_finds_its_table(zoo):
    pick = schema_picker.pick_schema("How many red pandas, I mean Red Panda, live here?", [zoo])
    assert pick.tables[0] == "animals"
    assert '"Red Panda" is a value of animals.species' in pick.schema_text


def test_join_tables_are_added(zoo):
    pick = schema_picker.pick_schema("List the keeper name for each zone of enclosures", [zoo])
    assert {"keepers", "enclosures", "animals"} <= set(pick.tables)
    assert "FK->keepers.keeper_id" in pick.schema_text
    assert "ticket_sales" not in pick.tables


def test_plural_and_camel_case():
    assert schema_picker.name_words("InvoiceLine") == ["invoice", "line"]
    assert schema_picker.question_words("São categories") == {"sao", "category"}


def test_place_columns_may_have_many_values(temp_data):
    path = temp_data / "many.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE stops (stop_city TEXT, nickname TEXT)")
    conn.executemany(
        "INSERT INTO stops VALUES (?, ?)", [(f"town {i}", f"nick {i}") for i in range(1500)]
    )
    conn.commit()
    conn.close()
    values = registry.add_source(str(path)).profile["values"]
    assert "town 1499" in values and "nick 1499" not in values


def test_ordinary_word_in_a_large_column_is_not_a_value():
    towns = ["Sales", "Lisbon"] + [f"town {i}" for i in range(1500)]
    profile = {
        "values": {t: ["places.town"] for t in towns},
        "counts": {"places.town": {t: 1 for t in towns}},
    }
    long_tail = schema_picker.long_tail_values(profile)
    hits = schema_picker.value_hits("total sales in Lisbon", profile["values"], long_tail)
    assert list(hits) == ["Lisbon"]


def test_inferred_join_without_declared_keys(temp_data):
    path = temp_data / "plain.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE ships (ship_code TEXT PRIMARY KEY);"
        "CREATE TABLE voyages (ship_code TEXT, days INTEGER);"
    )
    conn.close()
    keys = registry.add_source(str(path)).profile["tables"]["voyages"]["foreign_keys"]
    assert keys == [
        {"column": "ship_code", "table": "ships", "target": "ship_code", "inferred": True}
    ]
