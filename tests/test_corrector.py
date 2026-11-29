"""The corrector, with a made-up value dictionary."""
import pytest

from app.nlp.corrector import Dictionary, correct

VALUES = ["sao paulo", "santo andre", "rio de janeiro", "curitiba", "health beauty",
          "bed bath table", "porto belo", "porto bela"]


@pytest.fixture(scope="module")
def words():
    return Dictionary([{"values": {v: ["places.name"] for v in VALUES}, "tables": {}}])


@pytest.mark.parametrize("heard,wanted", [
    ("sow paulo", "sao paulo"),
    ("rio de janero", "rio de janeiro"),
    ("curitba", "curitiba"),
])
def test_misheard_words_are_fixed(words, heard, wanted):
    result = correct(f"How many people live in {heard}?", words)
    assert result["corrected_text"] == f"How many people live in {wanted}?"
    assert [(c["heard"], c["corrected"]) for c in result["corrections"]] == [(heard, wanted)]
    assert result["corrections"][0]["table_column"] == "places.name"
    assert result["ambiguous"] == []


@pytest.mark.parametrize("question", [
    "show me total revenue by month",
    "What is the average sales per category for the top 5 sellers?",
    "how many people live in sao paulo",
    "list health beauty and bed bath table",
])
def test_ordinary_and_exact_words_are_untouched(words, question):
    result = correct(question, words)
    assert result == {"corrected_text": question, "corrections": [], "ambiguous": []}


def test_stored_spelling_is_restored(words):
    result = correct("How many people live in São Paulo or Rio De Janeiro?", words)
    assert result["corrected_text"] == "How many people live in sao paulo or rio de janeiro?"
    assert result["corrections"] == []


def test_close_pair_is_asked_not_fixed(words):
    result = correct("sales in porto belu", words)
    assert result["corrections"] == []
    assert result["corrected_text"] == "sales in porto belu"
    assert result["ambiguous"] == [
        {"heard": "porto belu", "options": ["porto bela", "porto belo"]}
    ]


def test_rare_rival_is_treated_as_a_typo():
    values = {v: ["places.city"] for v in ("porto belo", "porto bela")}
    counts = {"places.city": {"porto belo": 600, "porto bela": 1}}
    words = Dictionary([{"values": values, "counts": counts, "tables": {}}])
    result = correct("sales in porto belu", words)
    assert result["corrected_text"] == "sales in porto belo"
    assert result["ambiguous"] == []


def test_large_columns_need_a_strong_match():
    towns = ["parecis", "barcelos"] + [f"town {i}" for i in range(1500)]
    profile = {
        "values": {t: ["places.town"] for t in towns},
        "counts": {"places.town": {t: 1 for t in towns}},
        "tables": {},
    }
    result = correct("who shipped the heaviest parcels", Dictionary([profile]))
    assert result["corrections"] == [] and result["ambiguous"] == []


@pytest.mark.parametrize("heard", ["all-est", "all list", "O list", "the oldest", "olest"])
def test_misheard_database_names(words, heard):
    result = correct(f"total sales in {heard}.", words, ["olist", "chinook"])
    assert result["corrected_text"].endswith("olist."), result
    assert result["corrections"][-1]["corrected"] == "olist"


@pytest.mark.parametrize("question", [
    "total sales in olist", "sales in the last", "sales in the list", "sales in all states",
    "orders in May", "orders in 2018", "customers in curitiba", "sales in the east",
    "sales in the last month",
])
def test_other_endings_are_not_database_names(words, question):
    result = correct(question, words, ["olist", "chinook"])
    assert result["corrected_text"] == question, result


def test_overlapping_phrases_are_corrected_once(words):
    result = correct("compare sow paulo with curitba", words)
    assert result["corrected_text"] == "compare sao paulo with curitiba"
    assert [c["heard"] for c in result["corrections"]] == ["sow paulo", "curitba"]
