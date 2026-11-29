# Runs create_readonly_user.sql as admin, taking the password from .env (never printed).
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from settings import setting


def main():
    admin = make_url(setting("PG_ADMIN_URL"))
    password = make_url(setting("PG_READONLY_URL")).password  # %40 becomes @ again
    script = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    query = sql.SQL(script).format(password=sql.Literal(password))
    try:
        with psycopg.connect(
            host=admin.host, port=admin.port, dbname=admin.database,
            user=admin.username, password=admin.password,
        ) as conn:
            conn.execute(query)
    except psycopg.Error as error:
        # print only the short message: the full one could quote the password
        raise SystemExit(f"Failed: {error.diag.message_primary or type(error).__name__}")
    print("Read-only user analyst_ro is ready.")


if __name__ == "__main__":
    main()
