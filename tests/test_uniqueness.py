"""The model is told which ids repeat, so people are not counted by a per-row id."""
import pytest

from app.nlp import schema_picker
from app.sql import generator, pipeline
from made_up import MARKET, build, fake_model

BY_PERSON = (
    "SELECT b.person_id, count(*) AS n FROM purchases p "
    "JOIN buyers b ON b.buyer_ref = p.buyer_ref GROUP BY b.person_id ORDER BY n DESC LIMIT 1"
)


@pytest.fixture
def market(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, market=MARKET)["market"]


def test_profile_counts_distinct_keys(market):
    columns = {c["name"]: c for c in market.profile["tables"]["purchases"]["columns"]}
    assert columns["buyer_ref"]["distinct"] == [4, 4]
    assert "distinct" not in columns["price"]


def test_schema_says_which_ids_repeat(market):
    text = schema_picker.pick_schema("top buyer by number of purchases", [market]).schema_text
    purchases = next(line for line in text.splitlines() if line.startswith("purchases("))
    assert "buyer_ref TEXT FK->buyers.buyer_ref (4 distinct of 4 rows: unique per row)" in purchases
    buyers = next(line for line in text.splitlines() if line.startswith("buyers("))
    assert "person_id TEXT [ann, bob] (2 distinct)" in buyers


def test_the_pattern_is_spelled_out(market):
    text = schema_picker.pick_schema("top buyer by number of purchases", [market]).schema_text
    assert ("NOTE: purchases.buyer_ref is new on every row. To count or rank per buyers entity, "
            "join buyers and GROUP BY buyers.person_id, never by buyer_ref.") in text


def table(*columns, keys=()):
    made = [{"name": n, "distinct": [d, f]} for n, d, f in columns]
    return {"columns": made, "primary_key": [made[0]["name"]], "foreign_keys": list(keys)}


@pytest.mark.parametrize("link,other", [
    ((2, 4), (3, 4)),  # the link already repeats
    ((4, 4), (4, 4)),  # no id that repeats
    ((4, 4), (1, 4)),  # a category such as a region, not an entity id
])
def test_no_note_without_the_pattern(link, other):
    key = {"column": "member_ref", "table": "members", "target": "member_ref"}
    profile = {"tables": {
        "loans": table(("loan_id", 4, 4), ("member_ref", *link), keys=[key]),
        "members": table(("member_ref", 4, 4), ("other_id", *other)),
    }}
    assert schema_picker.entity_notes(["loans", "members"], profile) == []


def test_the_rule_is_in_the_prompt():
    system, _ = generator.build_prompts("q", "sqlite", "s")
    assert "An id that is unique on every row" in system


def test_top_buyer_grouped_by_person(market, monkeypatch):
    """A model following the rule groups by person_id; the pipeline returns that person."""
    calls = fake_model(monkeypatch, BY_PERSON)
    result = pipeline.answer_text("top buyer by number of purchases")
    assert result["rows"] == [["ann", 3]]
    assert "unique per row" in calls[0]["schema"] and "person_id" in calls[0]["schema"]
