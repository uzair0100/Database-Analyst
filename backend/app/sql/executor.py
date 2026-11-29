"""Executor: runs checked SQL read-only, with a time limit and a row limit.

Why: second line of defence behind the guard. Each engine has its own way to stop a
slow query, and results must be turned into values that JSON can hold.
"""
import datetime
import math
import threading
import time
from contextlib import contextmanager
from decimal import Decimal

from app.config import MAX_ROWS, TIMEOUT_SECONDS


@contextmanager
def time_limit(conn, engine_name):
    """Stop the query after TIMEOUT_SECONDS."""
    if engine_name == "postgresql":
        conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        conn.exec_driver_sql(f"SET LOCAL statement_timeout = '{TIMEOUT_SECONDS}s'")
        yield
        return
    raw = conn.connection.dbapi_connection
    if engine_name == "sqlite":
        deadline = time.monotonic() + TIMEOUT_SECONDS
        raw.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        try:
            yield
        finally:
            raw.set_progress_handler(None, 0)
        return
    timer = threading.Timer(TIMEOUT_SECONDS, raw.interrupt)  # duckdb
    timer.start()
    try:
        yield
    finally:
        timer.cancel()


def json_safe(value):
    """Dates, Decimals, bytes and the rest become values JSON can hold."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, (float, Decimal)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (bytes, memoryview)):
        return f"<{len(bytes(value))} bytes>"
    return str(value)


def execute(source, safe_sql):
    """Return (columns, rows, row_count). Nothing is ever committed."""
    with source.db.connect() as conn:
        # no_parameters: a % or : inside the SQL is just text
        conn = conn.execution_options(no_parameters=True)
        with conn.begin() as transaction:
            with time_limit(conn, source.engine):
                result = conn.exec_driver_sql(safe_sql)
                columns = list(result.keys())
                rows = [[json_safe(v) for v in row] for row in result.fetchmany(MAX_ROWS)]
            transaction.rollback()
    return columns, rows, len(rows)
