"""The figures computed in Python must be right, and spoken the right way."""
import pytest

from app.sql import summarizer
from app.sql.llm import Reply
from app.sql.summarizer import compute_facts, spoken_number, summarize

SHOPS = [["North", 100], ["South", 300], ["East", 600]]


def result(columns, rows, sql="SELECT 1"):
    return {"action": "sql", "message": "", "columns": columns, "rows": rows, "sql": sql}


def fake_model(monkeypatch, sentence):
    seen = []

    def ask(system, user):
        seen.append(user)
        return Reply({"summary": sentence}, "fake", 0.0)

    monkeypatch.setattr(summarizer, "ask_json", ask)
    return seen


def test_max_min_mean_and_share():
    facts = compute_facts(["shop", "total_sales"], SHOPS)
    assert facts["row_count"] == 3
    assert (facts["max"], facts["max_label"]) == (600, "East")
    assert (facts["min"], facts["min_label"]) == (100, "North")
    assert facts["mean"] == pytest.approx(333.3333)
    assert facts["top_share_percent"] == 60.0
    assert "peak_period" not in facts


def test_peak_against_average_and_no_share_for_time_series():
    rows = [["2024-01", 80], ["2024-02", 100], ["2024-03", 120]]
    facts = compute_facts(["month", "orders"], rows)
    assert facts["peak_period"] == "2024-03"
    assert facts["peak_above_average_percent"] == 20.0
    assert "top_share_percent" not in facts
    named = compute_facts(["order_month", "orders"], [["Jan", 1], ["Feb", 3]])
    assert named["peak_period"] == "Feb" and "top_share_percent" not in named


def test_integer_years_are_labels_not_values():
    facts = compute_facts(["year", "orders"], [[2023, 5], [2024, 15]])
    assert (facts["column"], facts["peak_period"], facts["max"]) == ("orders", "2024", 15)


def test_name_column_is_preferred_over_id():
    rows = [["a1", "Kettle", 5], ["a2", "Teapot", 9]]
    assert compute_facts(["product_id", "product_name", "sold"], rows)["max_label"] == "Teapot"
    rows = [[7, "Rock", 5], [8, "Jazz", 9]]
    assert compute_facts(["GenreId", "Name", "tracks"], rows)["max_label"] == "Jazz"


def test_first_and_last_name_are_joined():
    rows = [[1, "Ada", "Byron", 40], [2, "Alan", "Kay", 10]]
    facts = compute_facts(["CustomerId", "FirstName", "LastName", "total"], rows)
    assert facts["max_label"] == "Ada Byron"


def test_no_share_for_averages_ids_or_cut_lists():
    assert "top_share_percent" not in compute_facts(["shop", "average_sales"], SHOPS)
    assert "top_share_percent" not in compute_facts(["shop_id", "sales"], [[1, 5], [2, 6]])
    cut = compute_facts(["shop", "total_sales"], SHOPS, "SELECT x FROM t LIMIT 3")
    assert "top_share_percent" not in cut


@pytest.mark.parametrize("value,spoken", [
    (37.62, "37.6"), (5, "5"), (0.0456, "0.0456"), (523.06, "523"), (15540, "15.5 thousand"),
    (99441, "99.4 thousand"), (1258681.34, "1.26 million"), (2_500_000_000, "2.5 billion"),
])
def test_rounding(value, spoken):
    assert spoken_number(value) == spoken


def test_underscores_become_spaces_in_labels():
    facts = compute_facts(["category", "revenue"], [["health_beauty", 9], ["bed_bath", 2]])
    assert facts["max_label"] == "health beauty"


def test_currency_only_when_the_column_names_it():
    assert "unit" not in compute_facts(["shop", "total"], SHOPS)
    assert "unit" not in compute_facts(["shop", "price"], SHOPS)  # which money is unknown
    assert compute_facts(["shop", "total_usd"], SHOPS)["unit"] == "US dollars"


def test_added_currency_is_removed(monkeypatch):
    fake_model(monkeypatch, "East leads with $600 dollars.")
    assert summarize("q", result(["shop", "total"], SHOPS)) == "East leads with 600."


def test_invented_scale_is_not_spoken(monkeypatch):
    fake_model(monkeypatch, "East tops the list with about 600k.")
    spoken = summarize("q", result(["shop", "total"], SHOPS))
    assert spoken == "I found 3 results. The highest is East with 600."


def test_supported_numbers_are_kept(monkeypatch):
    fake_model(monkeypatch, "East leads with 600, which is 60 percent.")
    spoken = summarize("q", result(["shop", "total"], SHOPS))
    assert spoken == "East leads with 600, which is 60 percent."


@pytest.mark.parametrize("question,column,value,spoken", [
    ("How many orders are there?", "count", 99441, "Orders: 99,441."),
    ("What is the average rating?", "avg_rating", 4.0864, "Average rating: 4.09."),
    ("How much is the total_usd?", "total_usd", 12, "Total usd: 12 US dollars."),
])
def test_single_value_uses_a_template(monkeypatch, question, column, value, spoken):
    seen = fake_model(monkeypatch, "should not be used")
    assert summarize(question, result([column], [[value]])) == spoken
    assert seen == []


def test_ties_name_nobody():
    rows = [["Chile", 9], ["Peru", 2], ["Cuba", 2], ["Fiji", 2]]
    facts = compute_facts(["country", "total"], rows)
    assert facts["max_label"] == "Chile" and facts["min_tied_count"] == 3
    assert "min_label" not in facts


def test_single_text_value():
    assert summarize("Which genre?", result(["name"], [["rock_and_roll"]])) == (
        "The answer is rock and roll."
    )


def test_refusals_are_spoken_without_a_model():
    assert summarize("q", {"action": "refuse", "message": "No."}) == "No."


@pytest.mark.parametrize("question,value,spoken", [
    ("how what is the count of shoppers in town", 15540, "The answer is 15,540."),
    ("top buyer please", 7, "The answer is 7."),
    ("and now only for the north", 12, "The answer is 12."),
    ("How many parcels went out?", 99999, "Parcels went out: 99,999."),
    ("What is the total weight?", 2328.6, "Total weight: 2,328.6."),
    ("How many parcels are there?", 100000, "Parcels: 100 thousand."),
    ("How many parcels are there?", 1258681, "Parcels: 1.26 million."),
])
def test_single_value_wording(question, value, spoken):
    assert summarize(question, result(["n"], [[value]])) == spoken


def test_the_time_span_is_said():
    answer = result(["n"], [[12]])
    answer["period"] = "In 2017, the last full year in the data"
    assert summarize("How many parcels last year?", answer) == (
        "In 2017, the last full year in the data, parcels: 12."
    )
    assert summarize("and the recent ones", answer) == (
        "In 2017, the last full year in the data, the answer is 12."
    )
