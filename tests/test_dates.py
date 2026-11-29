"""Relative dates are anchored to the data, column by column. Made-up data only."""
import datetime

import pytest

from app.nlp import schema_picker
from app.sql import dates, generator, pipeline
from made_up import MARKET, build, fake_model

YEAR_2023 = ("SELECT count(*) FROM purchases "
             "WHERE bought_on >= '2023-01-01' AND bought_on < '2024-01-01'")
ROLLING = ("SELECT count(*) FROM purchases "
           "WHERE bought_on >= (SELECT date(max(bought_on), '-1 year') FROM purchases)")
IN_2023 = "In 2023, the last full year in the data"


@pytest.fixture
def market(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, market=MARKET)["market"]


def test_each_date_column_has_its_own_range(market):
    columns = {c["name"]: c for c in market.profile["tables"]["purchases"]["columns"]}
    assert columns["bought_on"]["range"] == ["2022-03-01", "2024-02-10"]
    assert columns["due_date"]["range"] == ["2023-06-01", "2025-04-09"]


@pytest.mark.parametrize("latest,unit,start,end", [
    ("2024-02-10", "year", "2023-01-01", "2024-01-01"),
    ("2023-12-31", "year", "2023-01-01", "2024-01-01"),  # the year is complete
    ("2024-02-10", "quarter", "2023-10-01", "2024-01-01"),
    ("2024-10-17", "quarter", "2024-07-01", "2024-10-01"),
    ("2024-01-15", "month", "2023-12-01", "2024-01-01"),
    ("2024-02-29", "month", "2024-02-01", "2024-03-01"),
])
def test_last_full_span(latest, unit, start, end):
    assert dates.full_span(latest, unit) == (
        datetime.date.fromisoformat(start), datetime.date.fromisoformat(end))


def test_bounds_are_given_per_column_only_when_asked(market):
    text = schema_picker.pick_schema("purchases bought last year", [market]).schema_text
    assert ("(data from 2022-03-01 to 2024-02-10; last full year: "
            ">= '2023-01-01' and < '2024-01-01')") in text
    assert ">= '2024-01-01' and < '2025-01-01'" in text  # the other column has its own
    plain = schema_picker.pick_schema("purchases by town", [market]).schema_text
    assert "last full" not in plain and "(data from 2022-03-01" in plain


@pytest.mark.parametrize("question,sql,period", [
    ("how many purchases last year", YEAR_2023, IN_2023),
    ("how many purchases last year",
     "SELECT count(*) FROM purchases WHERE strftime('%Y', bought_on) = '2023'", IN_2023),
    ("how many purchases last year", ROLLING, None),  # never claim a span it did not use
    ("how many purchases", YEAR_2023, None),  # not a relative question
    ("how many recent purchases", ROLLING, dates.FROM_LATEST),
])
def test_the_span_is_spoken_only_if_the_sql_uses_it(market, monkeypatch, question, sql, period):
    fake_model(monkeypatch, sql)
    result = pipeline.answer_text(question)
    assert result["action"] == "sql", result["message"]
    assert result["period"] == period


def test_the_prompt_forbids_rolling_windows():
    system, _ = generator.build_prompts("sales last year", "sqlite", "s")
    assert "Never use a rolling window" in system and "never LIKE" in system
