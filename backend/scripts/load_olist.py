# Loads the 9 Olist CSV files into PostgreSQL so there is a real database to query.
# Safe to run twice: each table is dropped and recreated.
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from settings import DATA_DIR, setting

CHUNK_ROWS = 20_000  # only this many rows are in memory at once

PRIMARY_KEYS = [
    ("orders", "order_id"),
    ("customers", "customer_id"),
    ("products", "product_id"),
    ("sellers", "seller_id"),
    ("product_category_name_translation", "product_category_name"),
]
# (table, column, referenced table). The column has the same name in both tables.
FOREIGN_KEYS = [
    ("orders", "customer_id", "customers"),
    ("order_items", "order_id", "orders"),
    ("order_items", "product_id", "products"),
    ("order_items", "seller_id", "sellers"),
    ("order_payments", "order_id", "orders"),
    ("order_reviews", "order_id", "orders"),
    ("products", "product_category_name", "product_category_name_translation"),
]


def table_name(csv_path):
    return csv_path.stem.removeprefix("olist_").removesuffix("_dataset")


def create_database(url):
    """CREATE DATABASE must run outside a transaction, from another database."""
    engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        query = text("SELECT 1 FROM pg_database WHERE datname = :name")
        if not conn.execute(query, {"name": url.database}).scalar():
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
            print(f"Created database {url.database}")
    engine.dispose()


def parse_dates(chunk):
    for column in chunk.columns:
        if "date" in column or "timestamp" in column:
            chunk[column] = pd.to_datetime(chunk[column])
    return chunk


def load_table(engine, csv_path):
    name = table_name(csv_path)
    print(f"Loading {name} ...", flush=True)
    with engine.begin() as conn:  # one transaction: all rows or none
        conn.execute(text(f'DROP TABLE IF EXISTS "{name}" CASCADE'))
        # utf-8-sig removes the invisible marker at the start of the translation file
        for chunk in pd.read_csv(csv_path, chunksize=CHUNK_ROWS, encoding="utf-8-sig"):
            parse_dates(chunk).to_sql(name, conn, if_exists="append", index=False)


def try_statement(engine, statement):
    """Add one key. Messy data only causes a warning."""
    try:
        with engine.begin() as conn:
            conn.execute(text(statement))
    except DBAPIError as error:
        print(f"WARNING, skipped: {statement}\n  {str(error.orig).splitlines()[0]}")


def add_keys(engine):
    for table, column in PRIMARY_KEYS:
        try_statement(engine, f"ALTER TABLE {table} ADD PRIMARY KEY ({column})")
    for table, column, target in FOREIGN_KEYS:
        try_statement(
            engine,
            f"ALTER TABLE {table} ADD FOREIGN KEY ({column}) REFERENCES {target} ({column})",
        )


def print_counts(engine, names):
    print("\nRow counts:")
    with engine.connect() as conn:
        for name in names:
            count = conn.execute(text(f'SELECT count(*) FROM "{name}"')).scalar()
            print(f"  {name:36} {count:>10,}")


def main():
    url = make_url(setting("PG_ADMIN_URL"))
    csv_files = sorted((DATA_DIR / "olist").glob("*.csv"))
    if len(csv_files) != 9:
        raise SystemExit(f"Expected 9 CSV files in data/olist, found {len(csv_files)}")
    create_database(url)
    engine = create_engine(url)
    for csv_path in csv_files:
        load_table(engine, csv_path)
    add_keys(engine)
    print_counts(engine, [table_name(p) for p in csv_files])


if __name__ == "__main__":
    main()
