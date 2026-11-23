"""Runs the project's SQL queries on SQLite (no database server needed) and validates Query 1.

Why: the official database is PostgreSQL/MySQL (see sql/). SQLite is only a local FALLBACK so that
(1) reconciliation against the golden numbers can be checked anywhere and (2) result CSVs for
reports/sql_results/ exist. The PostgreSQL syntax is translated mechanically:
  x::numeric -> (x) * 1.0,  generate_series(0,47) -> recursive CTE.
Take your submission screenshots (EXPLAIN plan etc.) from real PostgreSQL / MySQL.
Usage: python scripts/sql_check_sqlite.py
"""
import json, math, re, sqlite3, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, SQLDIR, OUT = ROOT / "data/processed", ROOT / "sql", ROOT / "reports/sql_results"
OUT.mkdir(parents=True, exist_ok=True)

con = sqlite3.connect(":memory:")
con.create_function("SQRT", 1, lambda x: None if x is None else math.sqrt(x))
txn = pd.read_csv(PROC / "transactions_scored.csv"); seg = pd.read_csv(PROC / "segment_profile.csv")
txn.to_sql("fraud_txn", con, index=False); seg.to_sql("segment_profile", con, index=False)


def translate(sql):
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"::numeric", " * 1.0", sql)
    if "generate_series" in sql:
        sql = sql.replace("WITH params AS", "WITH RECURSIVE hrs(hour_index) AS (SELECT 0 UNION ALL SELECT hour_index + 1 FROM hrs WHERE hour_index < 47), params AS", 1)
        sql = sql.replace("generate_series(0, 47) AS h(hour_index)", "hrs h")
    return [s.strip() for s in sql.split(";") if s.strip()]


def run(file, names):
    stmts = translate((SQLDIR / file).read_text())
    for stmt, name in zip(stmts, names):
        df = pd.read_sql_query(stmt, con)
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name:38s} rows={len(df)}")
    return None


golden = json.loads((PROC / "golden_numbers.json").read_text())
rec = pd.read_sql_query("SELECT COUNT(*) AS transactions, SUM(is_fraud) AS fraud_count, "
                        "ROUND(SUM(CASE WHEN is_fraud = 1 THEN amount END), 2) AS total_fraud_loss FROM fraud_txn", con)
rec.to_csv(OUT / "00_reconciliation.csv", index=False)
print("SQL reconciliation :", rec.iloc[0].to_dict())
print("Python golden      :", {k: golden[k] for k in ("transactions", "fraud_count", "total_fraud_loss")})
assert int(rec.transactions[0]) == golden["transactions"] and int(rec.fraud_count[0]) == golden["fraud_count"]
assert abs(float(rec.total_fraud_loss[0]) - golden["total_fraud_loss"]) < 0.01, "fraud loss mismatch"
print("RECONCILIATION OK\n")

run("01_rolling_fraud_rate.sql", ["q1_rolling_fraud_rate", "q1_followup_peak_rolling_hour"])
run("02_volume_spike_detection.sql", ["q2_volume_spikes"])
run("03_peak_fraud_hours.sql", ["q3_peak_fraud_hours"])

# ---- manual validation of Query 1 for the segment with most fraud, done independently in pandas
top_seg = txn.groupby("risk_segment")["is_fraud"].sum().idxmax()
g = txn[txn.risk_segment == top_seg].groupby("hour_index").agg(txn_count=("txn_id", "size"), fraud_count=("is_fraud", "sum"))
rows = []
for h in g.index:
    w = g.loc[(g.index >= h - 2) & (g.index <= h)]       # RANGE on integer hour: hours h-2..h that exist
    rows.append((h, w.txn_count.sum(), w.fraud_count.sum()))
py = pd.DataFrame(rows, columns=["hour_index", "txn_3h", "fraud_3h"]).set_index("hour_index")
q1 = pd.read_csv(OUT / "q1_rolling_fraud_rate.csv")
sq = q1[q1.risk_segment == top_seg].set_index("hour_index")[["txn_3h", "fraud_3h"]]
ok = py.equals(sq.astype(py.dtypes.to_dict()))
print(f"Manual check of Query 1 for {top_seg}: pandas window == SQL window -> {ok}")
(OUT / "q1_manual_validation.txt").write_text(f"segment={top_seg}\nmatches_pandas={ok}\nhours_compared={len(py)}\n")
assert ok
