"""Independently recomputes every dashboard KPI from transactions_scored.csv and compares it with
threshold_curve.csv at thresholds 0.30 and 0.50 (brief evidence item for Week 4).
Writes reports/w4_kpi_reconciliation.md. Usage: python scripts/dashboard_vs_curve.py"""
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
txn = pd.read_csv(ROOT / "data/processed/transactions_scored.csv"); cur = pd.read_csv(ROOT / "data/processed/threshold_curve.csv")
lines = ["# Week 4 - dashboard KPIs vs threshold_curve.csv", "",
         "| Threshold | KPI | Recomputed from transactions | threshold_curve.csv | Match |", "|---|---|---|---|---|"]
allok = True
for t in (0.30, 0.50):
    f = txn.fraud_probability >= t; y = txn.is_fraud == 1
    mine = {"flagged": int(f.sum()), "tp": int((f & y).sum()), "fp": int((f & ~y).sum()), "fn": int((~f & y).sum()),
            "recall": (f & y).sum() / y.sum(), "fpr": (f & ~y).sum() / (~y).sum(), "prevented_loss": float(txn.loc[f & y, "amount"].sum())}
    ref = cur.loc[(cur.threshold - t).abs() < 1e-9].iloc[0]
    for k, v in mine.items():
        ok = abs(float(v) - float(ref[k])) <= (0.01 if k == "prevented_loss" else 1e-5 if k in ("recall", "fpr") else 0)
        allok &= ok
        lines.append(f"| {t:.2f} | {k} | {v:,.6f} | {float(ref[k]):,.6f} | {'yes' if ok else 'NO'} |")
(ROOT / "reports/w4_kpi_reconciliation.md").write_text("\n".join(lines) + "\n")
print("KPI reconciliation:", "ALL MATCH" if allok else "MISMATCH - investigate"); assert allok
