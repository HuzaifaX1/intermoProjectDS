"""
Load cleaned CSVs into the database.

  * Default (no setup):      SQLite file  database/netflix_ci.db
  * PostgreSQL:              export DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/netflix_ci
                             (requires: pip install sqlalchemy psycopg2-binary)

Usage:  python -m database.load_data
"""
from __future__ import annotations
import sqlite3, re
from pathlib import Path
import pandas as pd
from src.utils.config import PROCESSED, DB_DIR, DATABASE_URL, TABLES

SCHEMA = DB_DIR / "schema.sql"


def _sqlite_schema() -> str:
    """Translate the PostgreSQL DDL to SQLite (types are loosely typed there)."""
    ddl = SCHEMA.read_text()
    ddl = re.sub(r"DROP TABLE IF EXISTS[^;]*;", "", ddl, flags=re.S)
    return ddl


def load_sqlite(path: str) -> None:
    p = Path(path)
    if p.exists():
        p.unlink()
    con = sqlite3.connect(p)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(_sqlite_schema())
    cols = {t: [r[1] for r in con.execute(f"PRAGMA table_info({t})")] for t in TABLES}
    for t in TABLES:
        df = pd.read_csv(PROCESSED / f"{t}.csv")
        df = df[[c for c in cols[t] if c in df.columns]]
        if t in ("subscriptions", "churn_labels"):
            for c in ("auto_renew", "churned"):
                if c in df: df[c] = df[c].astype(int)
        df = df.astype(object).where(df.notna(), None)
        q = f"INSERT INTO {t} ({','.join(df.columns)}) VALUES ({','.join('?' * len(df.columns))})"
        con.executemany(q, df.itertuples(index=False, name=None))
        print(f"  loaded {t:<20} {len(df):>8,} rows")
    con.commit()
    bad = con.execute("PRAGMA foreign_key_check").fetchall()
    assert not bad, f"FK violations: {bad[:5]}"
    con.close()


def load_postgres(url: str) -> None:
    from sqlalchemy import create_engine, text   # imported lazily: optional dependency
    eng = create_engine(url)
    with eng.begin() as con:
        con.exec_driver_sql(SCHEMA.read_text())
    for t in TABLES:
        df = pd.read_csv(PROCESSED / f"{t}.csv")
        df.to_sql(t, eng, if_exists="append", index=False, method="multi", chunksize=5000)
        print(f"  loaded {t:<20} {len(df):>8,} rows")


def main() -> None:
    print(f"Loading into {DATABASE_URL.split('@')[-1]}")
    if DATABASE_URL.startswith("sqlite"):
        load_sqlite(DATABASE_URL.replace("sqlite:///", ""))
    else:
        load_postgres(DATABASE_URL)
    print("done.")


if __name__ == "__main__":
    main()
