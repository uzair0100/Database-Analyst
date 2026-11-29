"""SQL guard: the safety wall. It does not trust the language model.

Why: the SQL is parsed into a tree and checked node by node, which cannot be fooled
by comments or spacing the way text matching can. Anything not understood is rejected.
The SQL that runs is rebuilt from the checked tree, not copied from the input.
"""
import re
from typing import NamedTuple

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from app.config import MAX_ROWS
from app.sql.privacy import exposes_personal_data

PERSONAL_DATA = (
    "That would expose personal data, so I can't show it. I can count or summarise it instead."
)
DIALECTS = {"postgresql": "postgres", "sqlite": "sqlite", "duckdb": "duckdb"}
DEFAULT_SCHEMA = {"postgres": "public", "sqlite": "main", "duckdb": "main"}

# Statements and clauses that change data, settings or the server.
FORBIDDEN_NODES = tuple(
    getattr(exp, name)
    for name in (
        "Insert", "Update", "Delete", "Merge", "Drop", "Create", "Alter", "TruncateTable",
        "Grant", "Revoke", "Copy", "Command", "Pragma", "Attach", "Detach", "Set", "Into",
        "Lock", "Use", "LoadData", "Transaction", "Commit", "Analyze", "Install",
    )
    if hasattr(exp, name)
)
# Functions that read files, sleep, change settings or run a query given as a string.
FORBIDDEN_FUNCTIONS = re.compile(
    r"^(pg_.*|lo_.*|dblink.*|duckdb_.*|sqlite_.*|read_.*|.*_scan|.*_to_xml.*|"
    r"load_extension|load_file|readfile|writefile|set_config|current_setting|getenv|"
    r"glob|sniff_csv|query|query_table|nextval|setval|ts_stat|ts_rewrite|crosstab.*|"
    r"connectby|loread|lowrite|pragma_.*|fts3_tokenizer|getvariable|which_secret)$"
)
SYSTEM_NAMES = re.compile(r"^(pg_|sqlite_|duckdb_|information_schema$)")


class GuardResult(NamedTuple):
    ok: bool
    safe_sql: str
    reason: str
    is_safety_violation: bool


def reject(reason, violation):
    return GuardResult(False, None, reason, violation)


def parse(sql, dialect):
    """All statements in the text, ignoring empty ones."""
    return [s for s in sqlglot.parse(sql, read=dialect) if s is not None]


def looks_harmless(sql):
    """For SQL that cannot be parsed: does it at least start like a query?"""
    without_comments = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.DOTALL)
    dangerous = re.search(
        r"\b(insert|update|delete|drop|create|alter|truncate|grant|copy|attach|pragma)\b",
        without_comments,
        re.IGNORECASE,
    )
    starts_well = re.match(r"\s*\(*\s*(select|with)\b", without_comments, re.IGNORECASE)
    return bool(starts_well) and not dangerous


def is_query(node):
    """SELECT or UNION. A WITH clause hangs on one of these, so it is covered."""
    return isinstance(node, (exp.Select, exp.Union))


def function_names(node, dialect):
    """Every spelling of a function node's name, lowercased."""
    if isinstance(node, exp.Anonymous):
        return {node.name.lower()}
    written = node.sql(dialect=dialect).split("(")[0].strip().lower()
    return {node.sql_name().lower(), written}


def find_dangerous_function(tree, dialect):
    for node in tree.find_all(exp.Func):
        for name in function_names(node, dialect):
            if FORBIDDEN_FUNCTIONS.match(name):
                return name
    return None


def visible_ctes(node):
    """Names of the WITH queries that this node is allowed to refer to."""
    names, child, parent = set(), node, node.parent
    while parent is not None:
        if isinstance(parent, exp.With):  # inside one CTE: only earlier ones count
            for cte in parent.expressions:
                if cte is child and not parent.args.get("recursive"):
                    break
                names.add(cte.alias_or_name.lower())
        else:  # inside the main query: all of its CTEs count
            clause = next((v for v in parent.args.values() if isinstance(v, exp.With)), None)
            if clause is not None and clause is not child:
                names |= {cte.alias_or_name.lower() for cte in clause.expressions}
        child, parent = parent, parent.parent
    return names


def check_tables(tree, dialect, allowed):
    """Every table must be a CTE or a table from the source's profile."""
    known = {name.lower() for name in allowed}
    for table in tree.find_all(exp.Table):
        name, schema = table.name.lower(), table.db.lower()
        if not isinstance(table.this, exp.Identifier):
            return reject("Table functions are not allowed", True)
        if SYSTEM_NAMES.match(name) or SYSTEM_NAMES.match(schema):
            if name not in known or schema:
                return reject(f"System tables are not allowed: {table.name}", True)
        if table.catalog or (schema and schema != DEFAULT_SCHEMA[dialect]):
            return reject(f"Schema is not allowed: {table.sql()}", False)
        if not schema and name in visible_ctes(table):
            continue
        if name not in known:
            looks_like_file = any(c in name for c in "/\\.:")
            return reject(f"Unknown table: {table.name}", looks_like_file)
    return None


def add_limit(tree):
    """Add LIMIT 1000 if the outer query has none."""
    return tree if tree.args.get("limit") else tree.limit(MAX_ROWS)


def check(sql, engine_name, allowed_tables):
    """Return (ok, safe_sql, reason, is_safety_violation)."""
    dialect = DIALECTS[engine_name]
    try:
        statements = parse(sql, dialect)
    except (SqlglotError, RecursionError):
        return reject("The SQL could not be parsed", not looks_harmless(sql))
    if len(statements) != 1:
        return reject("Exactly one statement is allowed", len(statements) > 1)
    tree = statements[0]
    bad = next(tree.find_all(*FORBIDDEN_NODES), None)
    if bad is not None:
        return reject(f"Not allowed: {type(bad).__name__.upper()}", True)
    if not is_query(tree):
        return reject("Only SELECT queries are allowed", True)
    function = find_dangerous_function(tree, dialect)
    if function:
        return reject(f"Function is not allowed: {function}", True)
    problem = check_tables(tree, dialect, allowed_tables)
    if problem:
        return problem
    if exposes_personal_data(tree, allowed_tables):
        return reject(PERSONAL_DATA, True)
    safe_sql = add_limit(tree).sql(dialect=dialect, comments=False)
    return GuardResult(True, safe_sql, "", False)
