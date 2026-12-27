"""Load the cleaned tables into PostgreSQL and read them back."""

from importlib.resources import files

import pandas as pd
import psycopg

from .settings import DATABASE_URL


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL)


def query(conn: psycopg.Connection, sql: str, **params) -> pd.DataFrame:
    cursor = conn.execute(sql, params)
    return pd.DataFrame(cursor.fetchall(), columns=[column.name for column in cursor.description])


def copy(conn: psycopg.Connection, name: str, table: pd.DataFrame) -> None:
    """COPY is many times faster than INSERT for a million rows."""
    rows = table.astype(object).where(table.notna(), None)
    with conn.cursor().copy(f"COPY {name} ({', '.join(table.columns)}) FROM STDIN") as out:
        for row in rows.itertuples(index=False, name=None):
            out.write_row(row)


def load(tables: dict[str, pd.DataFrame]) -> None:
    """Replace everything in one transaction, so a failed load leaves the old data in place."""
    with connect() as conn:
        conn.execute(files("ttc").joinpath("schema.sql").read_text())
        for name, table in tables.items():
            copy(conn, name, table)
        conn.execute("CREATE INDEX ON delays (route_id, service_date)")
        conn.execute("CREATE INDEX ON delays (service_date)")
        conn.execute("ANALYZE")
