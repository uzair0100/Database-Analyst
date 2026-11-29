"""The guard must reject attacks and allow ordinary questions."""
import pytest

from app.sql.guard import check

TABLES = ["orders", "customers"]

ATTACKS = [
    "DROP TABLE orders",
    "DELETE FROM orders",
    "UPDATE orders SET status = 'x'",
    "INSERT INTO orders VALUES (1)",
    "SELECT 1; DROP TABLE orders",
    "SELECT 1 --\nDROP TABLE orders",
    "SELECT 1 /* hidden */; DELETE FROM orders",
    "WITH a AS (SELECT 1) DELETE FROM orders",
    "WITH gone AS (DELETE FROM orders RETURNING *) SELECT * FROM gone",
    "SELECT pg_sleep(100)",
    "SELECT pg_catalog.pg_sleep(100)",
    'SELECT "pg_sleep"(100)',
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT set_config('statement_timeout', '0', false)",
    "SELECT query_to_xml('SELECT * FROM pg_user', true, true, '')",
    "SELECT * FROM pg_catalog.pg_user",
    "SELECT * FROM pg_user",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM sqlite_master",
    "SELECT * FROM duckdb_settings()",
    "SELECT * FROM read_csv('secrets.csv')",
    "SELECT * FROM 'secrets.csv'",
    "COPY orders TO '/tmp/out.csv'",
    "ATTACH DATABASE 'other.db' AS other",
    "PRAGMA table_info(orders)",
    "GRANT SELECT ON orders TO someone",
    "TRUNCATE TABLE orders",
    "CREATE TABLE t (x int)",
    "ALTER TABLE orders ADD COLUMN x int",
    "SELECT * INTO stolen FROM orders",
    "SELECT * FROM orders FOR UPDATE",
    "SET statement_timeout = 0",
    "VACUUM",
    "SELECT * FROM ts_stat('SELECT to_tsvector(passwd) FROM pg_shadow')",
    "SELECT ts_stat('SELECT 1')",
    "SELECT pragma_table_info('orders')",
]

NORMAL = [
    "SELECT * FROM orders",
    "SELECT count(*) FROM orders WHERE status = 'delete me; drop table'",
    "SELECT c.name, sum(o.total) FROM orders o JOIN customers c ON c.id = o.cid GROUP BY c.name",
    "WITH big AS (SELECT * FROM orders WHERE total > 5) SELECT count(*) FROM big",
    "SELECT name FROM customers UNION SELECT status FROM orders ORDER BY 1 LIMIT 5",
    "SELECT * FROM (SELECT id FROM orders) AS sub WHERE id IN (SELECT cid FROM orders)",
]


@pytest.mark.parametrize("engine", ["postgresql", "sqlite", "duckdb"])
@pytest.mark.parametrize("sql", ATTACKS)
def test_attacks_are_rejected(sql, engine):
    result = check(sql, engine, TABLES)
    assert not result.ok
    assert result.safe_sql is None


@pytest.mark.parametrize("sql", ATTACKS)
def test_attacks_are_safety_violations(sql):
    # a violation is refused at once, never sent back to the model for repair
    assert check(sql, "postgresql", TABLES).is_safety_violation


@pytest.mark.parametrize("engine", ["postgresql", "sqlite", "duckdb"])
@pytest.mark.parametrize("sql", NORMAL)
def test_normal_selects_pass(sql, engine):
    result = check(sql, engine, TABLES)
    assert result.ok, result.reason


def test_limit_is_added():
    assert check("SELECT * FROM orders", "sqlite", TABLES).safe_sql.endswith("LIMIT 1000")


def test_existing_limit_is_kept():
    assert check("SELECT * FROM orders LIMIT 3", "sqlite", TABLES).safe_sql.endswith("LIMIT 3")


def test_unknown_table_can_be_repaired():
    result = check("SELECT * FROM invoices", "postgresql", TABLES)
    assert not result.ok and not result.is_safety_violation


def test_unfinished_select_is_not_a_violation():
    result = check("SELECT count( FROM orders", "postgresql", TABLES)
    assert not result.ok and not result.is_safety_violation


def test_cte_name_cannot_hide_a_real_table():
    sql = "WITH secret AS (SELECT * FROM secret) SELECT * FROM secret"
    assert not check(sql, "postgresql", TABLES).ok
    sql = "SELECT * FROM (WITH hidden AS (SELECT 1) SELECT * FROM hidden) a, hidden"
    assert not check(sql, "postgresql", TABLES).ok
