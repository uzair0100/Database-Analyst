"""Profiler: learns a database by looking at it, once, and caches the result.

Why: nothing is written for a particular database. Tables, keys, sample values and
the value dictionary (used to spot values in questions) all come from here.
"""
import json
import re

from sqlalchemy import inspect, text

from app.config import CACHE_DIR
from app.sources.sensitive import is_sensitive

VERSION = 5  # 5 flags sensitive columns and stops storing their values
MAX_DISTINCT = 1000  # a text column with more values is not a "category"
MAX_DISTINCT_PLACES = 10_000  # people say place names, and there are many of them
PLACE_WORDS = {"city", "town", "state", "country", "region", "category", "brand"}
MAX_VALUES = 20_000  # per source
MAX_AVG_LENGTH = 40  # longer means free text
SAMPLE_ROWS = 1000
KEY_WORDS = {"id", "key", "ref", "code", "uuid", "number", "no"}  # last word of a key's name
DATE_WORDS = {"date", "time", "day", "month", "at", "on"}
ISO_DATE = re.compile(r"\d{4}-\d{2}(-\d{2})?")


def profile_source(source_id, engine_name, db, fingerprint):
    """Return the profile, from data/cache/<id>.json if it still matches."""
    cache = CACHE_DIR / f"{source_id}.json"
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("fingerprint") == fingerprint and saved.get("version") == VERSION:
            return saved
    profile = build_profile(engine_name, db)
    profile.update(fingerprint=fingerprint, version=VERSION)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(profile, ensure_ascii=False), encoding="utf-8")
    return profile


def build_profile(engine_name, db):
    """Read the structure first, then look at the data."""
    reader = read_duckdb_schema if engine_name == "duckdb" else read_schema
    tables = reader(db)
    values, counts = {}, {}
    quote = db.dialect.identifier_preparer.quote
    with db.connect() as conn:
        for table_name, table in tables.items():
            table["row_count"] = conn.execute(
                text(f"SELECT count(*) FROM {quote(table_name)}")
            ).scalar()
            for column in table["columns"]:
                column["sensitive"] = is_sensitive(column["name"])
                if column["sensitive"]:  # no samples, ranges or dictionary values
                    column["samples"] = []
                    continue
                profile_keys_and_dates(conn, quote, table_name, table, column)
                profile_column(conn, quote, table_name, column, values, counts)
    if not any(table["foreign_keys"] for table in tables.values()):
        infer_foreign_keys(tables)
    return {"tables": tables, "values": values, "counts": counts}


def new_table(columns):
    return {"columns": columns, "primary_key": [], "foreign_keys": []}


def foreign_key(column, table, target, inferred=False):
    return {"column": column, "table": table, "target": target, "inferred": inferred}


def type_name(column_type):
    try:
        return str(column_type)
    except Exception:  # some database-specific types cannot be printed
        return type(column_type).__name__.upper()


def read_schema(db):
    """PostgreSQL and SQLite: SQLAlchemy's inspector."""
    inspector = inspect(db)
    tables = {}
    for name in inspector.get_table_names() + inspector.get_view_names():
        table = new_table(
            [{"name": c["name"], "type": type_name(c["type"])} for c in inspector.get_columns(name)]
        )
        table["primary_key"] = inspector.get_pk_constraint(name).get("constrained_columns") or []
        for key in inspector.get_foreign_keys(name):
            for column, target in zip(key["constrained_columns"], key["referred_columns"]):
                table["foreign_keys"].append(foreign_key(column, key["referred_table"], target))
        tables[name] = table
    return tables


def read_duckdb_schema(db):
    """DuckDB: its own catalog functions (the SQLAlchemy inspector fails on DuckDB 2)."""
    tables = {}
    with db.connect() as conn:
        columns = conn.execute(text(
            "SELECT table_name, column_name, data_type FROM duckdb_columns() "
            "WHERE schema_name = 'main' AND NOT internal ORDER BY table_name, column_index"
        ))
        for table_name, column, kind in columns:
            tables.setdefault(table_name, new_table([]))["columns"].append(
                {"name": column, "type": kind}
            )
        keys = conn.execute(text(
            "SELECT table_name, constraint_type, constraint_column_names, referenced_table, "
            "referenced_column_names FROM duckdb_constraints() WHERE schema_name = 'main'"
        ))
        for table_name, kind, cols, target, target_cols in keys:
            if kind == "PRIMARY KEY":
                tables[table_name]["primary_key"] = list(cols)
            elif kind == "FOREIGN KEY":
                tables[table_name]["foreign_keys"] += [
                    foreign_key(c, target, t) for c, t in zip(cols, target_cols)
                ]
    return tables


def is_text(column_type):
    return any(word in column_type.upper() for word in ("CHAR", "TEXT", "ENUM", "STRING"))


def is_id_like(name):
    return name.lower() == "id" or name.lower().endswith("_id") or name.endswith(("Id", "ID"))


def is_place(name):
    """'customer_city', 'BillingCountry': split into words and look for a place word."""
    words = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name).lower()
    return bool(PLACE_WORDS & set(re.split(r"[^a-z]+", words)))


def last_words(name):
    return re.split(r"[^a-z]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name).lower())


def is_key_like(table, column):
    name = column["name"]
    linked = {key["column"] for key in table["foreign_keys"]} | set(table["primary_key"])
    return name in linked or is_id_like(name) or last_words(name)[-1] in KEY_WORDS


def may_hold_dates(column):
    kind = column["type"].upper()
    if "DATE" in kind or "TIMESTAMP" in kind:
        return True
    return is_text(kind) and bool(DATE_WORDS & set(last_words(column["name"])))


def profile_keys_and_dates(conn, quote, table_name, table, column):
    """Distinct counts tell which ids repeat; date ranges tell what "today" is."""
    col, source = quote(column["name"]), quote(table_name)
    if is_key_like(table, column):
        distinct, filled = conn.execute(
            text(f"SELECT count(DISTINCT {col}), count({col}) FROM {source}")
        ).one()
        column["distinct"] = [distinct, filled]
    if may_hold_dates(column):
        low, high = conn.execute(text(f"SELECT min({col}), max({col}) FROM {source}")).one()
        ends = [str(value)[:10] for value in (low, high) if value is not None]
        if len(ends) == 2 and all(ISO_DATE.fullmatch(end) for end in ends):
            column["range"] = ends


def profile_column(conn, quote, table_name, column, values, counts):
    """Add 3 sample values, and store category values in the dictionary."""
    col, table = quote(column["name"]), quote(table_name)
    sample = conn.execute(text(
        f"SELECT DISTINCT v FROM (SELECT {col} AS v FROM {table} "
        f"WHERE {col} IS NOT NULL LIMIT {SAMPLE_ROWS}) AS s LIMIT 3"
    ))
    column["samples"] = [str(row[0])[:40] for row in sample]
    if not is_text(column["type"]) or is_id_like(column["name"]) or len(values) >= MAX_VALUES:
        return
    distinct, length = conn.execute(
        text(f"SELECT count(DISTINCT {col}), avg(length({col})) FROM {table}")
    ).one()
    limit = MAX_DISTINCT_PLACES if is_place(column["name"]) else MAX_DISTINCT
    if not distinct or distinct > limit or length > MAX_AVG_LENGTH:
        return
    rows = conn.execute(text(
        f"SELECT {col}, count(*) AS n FROM {table} WHERE {col} IS NOT NULL "
        f"GROUP BY {col} ORDER BY n DESC, {col}"
    ))
    key = f"{table_name}.{column['name']}"
    for value, count in rows:  # most frequent first
        if len(values) >= MAX_VALUES and str(value) not in values:
            break
        values.setdefault(str(value), []).append(key)
        counts.setdefault(key, {})[str(value)] = count


def infer_foreign_keys(tables):
    """No declared keys: a column named like another table's primary key is a likely join."""
    primary = {}
    for name, table in tables.items():
        if len(table["primary_key"]) == 1 and table["primary_key"][0].lower() != "id":
            primary[table["primary_key"][0].lower()] = (name, table["primary_key"][0])
    for name, table in tables.items():
        for column in table["columns"]:
            match = primary.get(column["name"].lower())
            if match and match[0] != name:
                table["foreign_keys"].append(foreign_key(column["name"], *match, inferred=True))
