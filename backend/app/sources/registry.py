"""Source registry: turns a connection string or a file into a read-only database.

Why: the rest of the app only sees `Source` objects, so a database it has never
seen works the same way as any other. Every engine is opened read-only here.
"""
import logging
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import duckdb
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config import BACKEND_DIR, UPLOAD_DIR, setting
from app.sources.profiler import profile_source

log = logging.getLogger(__name__)
SQLITE_SUFFIXES = {".sqlite", ".db"}
FILE_SUFFIXES = SQLITE_SUFFIXES | {".duckdb", ".csv"}
SOURCES = {}  # id -> Source


@dataclass
class Source:
    id: str
    name: str
    engine: str  # postgresql, sqlite or duckdb (also the sqlglot dialect name)
    db: object  # read-only SQLAlchemy engine
    profile: dict
    path: str = None  # the database file, for file sources


def slug(text):
    """A safe lowercase identifier, used for ids, file names and CSV table names."""
    cleaned = re.sub(r"\W+", "_", text.lower()).strip("_") or "source"
    return f"t_{cleaned}" if cleaned[0].isdigit() else cleaned


def mask(target):
    """Hide the password in a URL before it is printed or logged."""
    return re.sub(r"(://[^:/@\s]+:)[^\s]*@", r"\1***@", str(target))


def open_sqlite(path):
    """SQLite with mode=ro: the file cannot be changed."""
    uri = f"{path.as_uri()}?mode=ro"
    return create_engine(
        "sqlite://", creator=lambda: sqlite3.connect(uri, uri=True, check_same_thread=False)
    )


def open_duckdb(path):
    """DuckDB read-only, and unable to read other files from inside a query."""
    return create_engine(
        f"duckdb:///{path.as_posix()}",
        connect_args={"read_only": True, "config": {"enable_external_access": False}},
    )


def load_csv(csv_path, table):
    """Copy a CSV into a new DuckDB file under data/uploads/ and return its path."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target, number = UPLOAD_DIR / f"{table}.duckdb", 2
    while target.exists():  # never overwrite an earlier upload
        target, number = UPLOAD_DIR / f"{table}_{number}.duckdb", number + 1
    with duckdb.connect(str(target)) as conn:
        conn.execute(
            f'CREATE TABLE "{table}" AS SELECT * FROM read_csv_auto(?)', [str(csv_path)]
        )
    return target


def file_path_of(target):
    """The file behind a path or a sqlite/duckdb URL, or None for a server URL."""
    if "://" not in target:
        path = Path(target)
    elif target.startswith(("sqlite", "duckdb")):
        path = Path(make_url(target).database or "")
    else:
        return None
    return (BACKEND_DIR / path).resolve()  # relative paths start at backend/


def open_file(path, name):
    """Return (engine name, read-only engine, database file) for a database or CSV file."""
    suffix = path.suffix.lower()
    if suffix not in FILE_SUFFIXES:
        raise ValueError(f"Unsupported file type: {suffix or '(none)'}")
    if not path.is_file():
        raise ValueError(f"File not found: {path}")
    if suffix in SQLITE_SUFFIXES:
        return "sqlite", open_sqlite(path), path
    if suffix == ".csv":
        copy = load_csv(path, slug(name))
        return "duckdb", open_duckdb(copy), copy
    return "duckdb", open_duckdb(path), path


def open_server(target):
    """Only PostgreSQL: it is the one server database we can force to be read-only."""
    url = make_url(target)
    if url.get_backend_name() != "postgresql":
        raise ValueError("Supported: PostgreSQL URLs, and SQLite, DuckDB or CSV files")
    url = url.set(drivername="postgresql+psycopg")
    return "postgresql", create_engine(url, connect_args={"connect_timeout": 10})


def add_source(conn_string_or_path, name=None):
    """Open, profile and register a source. The same name replaces the old one."""
    target = str(conn_string_or_path).strip()
    path = file_path_of(target)
    if path:
        name = name or path.stem
        engine_name, db, stored = open_file(path, name)
        fingerprint = f"{path}|{path.stat().st_mtime_ns}"
    else:
        name = name or make_url(target).database or "database"
        engine_name, db = open_server(target)
        stored = None
        fingerprint = mask(target)
    source_id = slug(name)
    profile = profile_source(source_id, engine_name, db, fingerprint)
    SOURCES[source_id] = Source(
        source_id, name, engine_name, db, profile, str(stored) if stored else None
    )
    log.info("Registered %s (%s) from %s", name, engine_name, mask(target))
    return SOURCES[source_id]


def default_sources(listing):
    """"name:VARIABLE,other:VARIABLE" -> [(name, VARIABLE)]."""
    pairs = (item.split(":", 1) for item in (listing or "").split(",") if ":" in item)
    return [(name.strip(), variable.strip()) for name, variable in pairs]


def register_defaults():
    """Register the sources listed in DEFAULT_SOURCES in .env.

    Each entry names a source and the variable holding its URL or path, so no
    database name is written in the code. One failing does not stop the others.
    """
    listed = default_sources(setting("DEFAULT_SOURCES"))
    if not listed:
        log.warning("DEFAULT_SOURCES is empty in backend/.env: no source is registered")
    for name, variable in listed:
        target = setting(variable)
        if not target:
            log.warning("Could not register %s: %s is not set", name, variable)
            continue
        try:
            add_source(target, name)
        except Exception as error:
            log.warning("Could not register %s: %s", name, mask(error))
