"""
Read-only database access used by the copilot and the Streamlit app.

SQLite (default) is opened with mode=ro, so even a bug in the SQL validator cannot modify data.
PostgreSQL (DATABASE_URL=postgresql+psycopg2://...) uses a read-only transaction + statement_timeout.
"""
from __future__ import annotations
import sqlite3, time
from contextlib import contextmanager
import pandas as pd
from src.utils.config import DATABASE_URL, DB_DIR

IS_SQLITE = DATABASE_URL.startswith("sqlite")
ROW_CAP_DEFAULT = 1000
TIMEOUT_DEFAULT = 10.0


class QueryTimeout(Exception):
    pass


@contextmanager
def connect(timeout_s: float = TIMEOUT_DEFAULT):
    if IS_SQLITE:
        path = DATABASE_URL.replace("sqlite:///", "")
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        t0 = time.time()

        def _guard():
            return 1 if time.time() - t0 > timeout_s else 0       # non-zero aborts the statement
        con.set_progress_handler(_guard, 50_000)
        try:
            yield con
        finally:
            con.close()
    else:  # PostgreSQL
        import psycopg2
        url = DATABASE_URL.replace("postgresql+psycopg2://", "postgresql://")
        con = psycopg2.connect(url, options=f"-c statement_timeout={int(timeout_s * 1000)} -c default_transaction_read_only=on")
        try:
            yield con
        finally:
            con.close()


def run_query(sql: str, row_cap: int = ROW_CAP_DEFAULT, timeout_s: float = TIMEOUT_DEFAULT):
    """Execute a (pre-validated) SELECT. Returns (DataFrame, truncated: bool)."""
    with connect(timeout_s) as con:
        cur = con.cursor()
        try:
            cur.execute(sql)
        except sqlite3.OperationalError as e:
            if "interrupted" in str(e).lower():
                raise QueryTimeout(f"Query exceeded {timeout_s}s timeout") from e
            raise
        cols = [d[0] for d in cur.description]
        rows = cur.fetchmany(row_cap + 1)
    truncated = len(rows) > row_cap
    return pd.DataFrame(rows[:row_cap], columns=cols), truncated


def read_df(sql: str, params=None) -> pd.DataFrame:
    """Trusted internal queries (dashboard / reports) - still read-only connection."""
    with connect(30) as con:
        return pd.read_sql(sql, con, params=params)


def schema() -> dict[str, list[str]]:
    with connect() as con:
        if IS_SQLITE:
            tabs = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")]
            return {t: [r[1] for r in con.execute(f"PRAGMA table_info({t})")] for t in tabs}
        cur = con.cursor()
        cur.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name, ordinal_position")
        out: dict[str, list[str]] = {}
        for t, c in cur.fetchall():
            out.setdefault(t, []).append(c)
        return out
