"""Execute all 37 SQL business questions against the SQLite build and save a results report."""
import sqlite3, sys, time
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from database import sql_builder as b
from src.utils.config import DB_DIR, REPORTS

def run(verbose=True):
    con = sqlite3.connect(DB_DIR / "netflix_ci.db")
    md, summary = ["# SQL business questions - executed results (SQLite build)\n"], []
    for n, tier, title, text, _ in b.Q:
        sql = b.sqlite_query(n); t0 = time.time()
        try:
            df = pd.read_sql(sql, con); status = "OK"; err = ""
        except Exception as e:
            df, status, err = pd.DataFrame(), "ERROR", str(e)
        dt = time.time() - t0
        summary.append((n, tier, title, status, len(df), round(dt, 2), err))
        md.append(f"\n## Q{n:02d} [{tier}] {title}\n*{text}*\n\nrows: **{len(df)}**  |  {status} {err}\n")
        if len(df): md.append(df.head(10).to_markdown(index=False) + "\n")
        if verbose: print(f"Q{n:02d} {status:5} rows={len(df):>5} {dt:5.2f}s  {err[:120]}")
    (REPORTS / "sql_results.md").write_text("\n".join(md))
    return summary

if __name__ == "__main__":
    s = run(); bad = [x for x in s if x[3] != "OK"]
    print(f"\n{len(s)-len(bad)}/{len(s)} queries executed OK")
    sys.exit(1 if bad else 0)
