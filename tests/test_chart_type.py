"""The chart choice follows from the shape of the result."""
import pytest

from app.sql.chart_type import choose_chart


@pytest.mark.parametrize("columns,rows,kind,x,y", [
    (["count"], [[99441]], "number", None, "count"),
    (["name"], [["Rock"]], "table", None, None),  # one value, not a number
    (["month", "orders"], [["2024-01", 3], ["2024-02", 5]], "line", "month", "orders"),
    (["year", "total"], [[2023, 3.5], [2024, 5.0]], "line", "year", "total"),
    (["sold_date", "total"], [["2024-01-01", 3], ["2024-01-02", 5]], "line", "sold_date", "total"),
    (["city", "sales"], [["Oslo", 3], ["Rome", 5]], "bar", "city", "sales"),
    (["shop_id", "shop_name", "sold"], [["a", "Kettle", 2], ["b", "Pot", 1]], "bar",
     "shop_name", "sold"),
    (["city", "sales"], [["Oslo", 3]], "table", None, None),  # never a one-bar chart
    (["a", "b"], [[1, 2]], "table", None, None),
    (["city", "town"], [["Oslo", "Rome"]], "table", None, None),  # nothing to plot
    (["a", "b"], [], "table", None, None),
])
def test_chart_choice(columns, rows, kind, x, y):
    chart = choose_chart(columns, rows)
    assert (chart["chart_type"], chart["x"], chart["y"]) == (kind, x, y)


def test_too_many_bars_become_a_table():
    rows = [[f"city {i}", i] for i in range(26)]
    assert choose_chart(["city", "sales"], rows)["chart_type"] == "table"
    assert choose_chart(["city", "sales"], rows[:25])["chart_type"] == "bar"


def test_long_labels_are_drawn_horizontally():
    assert choose_chart(["c", "n"], [["Rome", 1], ["Oslo", 2]])["horizontal"] is False
    assert choose_chart(["c", "n"], [["Rio de Janeiro", 1], ["Oslo", 2]])["horizontal"] is True


def test_repeated_periods_are_not_one_line():
    rows = [["2024-01", "North", 1], ["2024-01", "South", 2]]
    assert choose_chart(["month", "region", "total"], rows)["chart_type"] == "table"


def test_first_and_last_name_make_the_label():
    rows = [["Ada", "Byron", 4], ["Alan", "Kay", 2]]
    chart = choose_chart(["FirstName", "LastName", "total"], rows)
    assert (chart["x"], chart["x_extra"]) == ("FirstName", "LastName")
