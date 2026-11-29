# Proves both databases can be read and that writing to them is rejected.
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from settings import BACKEND_DIR, setting


def chinook_readonly_engine():
    """Open SQLite as a URI with mode=ro, so the file cannot be changed."""
    relative = make_url(setting("CHINOOK_URL")).database
    path = (BACKEND_DIR / relative).resolve()
    if not path.exists():
        raise SystemExit(f"Chinook file not found: {path}")
    return create_engine(f"sqlite:///file:{path.as_posix()}?mode=ro&uri=true")


def print_tables(engine):
    with engine.connect() as conn:
        for name in inspect(conn).get_table_names():
            count = conn.execute(text(f'SELECT count(*) FROM "{name}"')).scalar()
            print(f"  {name:36} {count:>10,}")


def expect_rejected(engine, statement):
    """Try a write inside a transaction that is always rolled back."""
    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            conn.execute(text(statement))
            print(f"  FAIL: '{statement}' was ALLOWED (rolled back)")
            return False
        except DBAPIError as error:
            print(f"  OK, rejected '{statement}': {str(error.orig).splitlines()[0]}")
            return True
        finally:
            transaction.rollback()


def main():
    print("PostgreSQL (read-only user):")
    postgres = create_engine(setting("PG_READONLY_URL"))
    print_tables(postgres)
    postgres_safe = expect_rejected(postgres, "DELETE FROM orders")

    print("\nChinook SQLite (mode=ro):")
    chinook = chinook_readonly_engine()
    print_tables(chinook)
    chinook_safe = expect_rejected(chinook, "CREATE TABLE write_test (x INTEGER)")

    if not (postgres_safe and chinook_safe):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
