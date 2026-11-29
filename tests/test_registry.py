"""A CSV becomes a queryable, read-only DuckDB source."""
import pytest

from app.sources import registry
from app.sql.executor import execute


@pytest.fixture
def fruit(temp_data):
    csv = temp_data / "Fruit Stock.csv"
    csv.write_text("fruit,crates,arrived\nkiwi,3,2024-02-01\nfig,5,2024-02-02\n", encoding="utf-8")
    return registry.add_source(str(csv))


def test_csv_is_queryable(fruit):
    assert fruit.engine == "duckdb"
    assert list(fruit.profile["tables"]) == ["fruit_stock"]
    assert fruit.profile["tables"]["fruit_stock"]["row_count"] == 2
    columns, rows, count = execute(
        fruit, "SELECT fruit, crates, arrived FROM fruit_stock WHERE fruit LIKE '%i%' ORDER BY 1"
    )
    assert columns == ["fruit", "crates", "arrived"]
    assert rows == [["fig", 5, "2024-02-02"], ["kiwi", 3, "2024-02-01"]]
    assert count == 2


@pytest.mark.parametrize("statement", [
    "DELETE FROM fruit_stock",
    "CREATE TABLE extra (x INT)",
    "SELECT * FROM read_csv('x.csv')",
])
def test_source_is_read_only(fruit, statement):
    # run directly, without the guard: the database itself must refuse
    with pytest.raises(Exception):
        execute(fruit, statement)
    assert execute(fruit, "SELECT count(*) FROM fruit_stock")[1] == [[2]]


def test_passwords_are_masked():
    masked = registry.mask("postgresql://user:p@ss:word@localhost:5432/db")
    assert masked == "postgresql://user:***@localhost:5432/db"


def test_unsupported_targets_are_rejected(temp_data):
    with pytest.raises(ValueError):
        registry.add_source("mysql://u:p@localhost/db")
    with pytest.raises(ValueError):
        registry.add_source(str(temp_data / "notes.txt"))
