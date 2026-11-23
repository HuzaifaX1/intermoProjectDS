"""Creates the four report skeletons in reports/ and fills them with TABLES computed from your outputs.

The brief requires memos/report commentary to be in YOUR OWN WORDS and to reflect YOUR results, so this
script writes numbers and prompts only - every '>> YOUR ANALYSIS' block is left for you to write.
Existing files are never overwritten unless you pass --force.
Usage: python scripts/make_report_tables.py [--force]
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
P, S, R = ROOT / "data/processed", ROOT / "reports/sql_results", ROOT / "reports"
FORCE = "--force" in sys.argv


def md(df, floatfmt=4):
    if df is None or len(df) == 0:
        return "_(no rows returned - for spikes this means none met the rules; otherwise run the previous step first)_\n"
    d = df.copy()
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns) + "\n"
    def f(v):
        if isinstance(v, float):
            return f"{v:,.{floatfmt}f}"
        if isinstance(v, (int, np.integer)):
            return f"{v:,}"
        return str(v)
    return head + "\n".join("| " + " | ".join(f(v) for v in row) + " |" for row in d.itertuples(index=False)) + "\n"


def rd(path):
    return pd.read_csv(path) if Path(path).exists() else None


def write(name, text):
    path = R / name
    if path.exists() and not FORCE:
        print("kept existing", name, "(use --force to overwrite)"); return
    path.write_text(text, encoding="utf-8"); print("wrote", name)


audit = json.loads((P / "data_quality_audit.json").read_text())
golden = json.loads((P / "golden_numbers.json").read_text())
txn = pd.read_csv(P / "transactions_scored.csv"); cur = pd.read_csv(P / "threshold_curve.csv")
models = rd(P / "model_comparison.csv"); seg = rd(P / "segment_profile.csv")
Y = ">> YOUR ANALYSIS (write in your own words, 1 short paragraph): "

# ------------------------------------------------------------------ week 1
w1 = f"""# Week 1 - Data Quality Report

## 1. Data audit (Notebook 01, Cells 3-4)
{md(pd.DataFrame({'check': list(audit), 'value': list(audit.values())}), 4)}
{Y}what did the audit tell you (duplicates, fraud rate, zero amounts)? How many of the removed duplicates were fraud?

## 2. Feature engineering explained
{Y}Hour_of_Day (and why it is RELATIVE to the capture window, not a clock time).
{Y}Behavioural Risk Segments (K-Means on V1-V28, Class not used).
{Y}RobustScaler (median and IQR) and why not StandardScaler.
{Y}SMOTE at sampling_strategy=0.10, train only, and why not 1:1.

## 3. Model comparison (5-fold stratified CV, out-of-fold)
{md(models)}
{Y}which model won on PR-AUC and why you chose it (do not lead with accuracy).

## 4. Threshold trade-off at 0.3 / 0.5 / 0.7
{md(cur[cur.threshold.isin([0.3, 0.5, 0.7])][['threshold','flagged','tp','fp','fn','precision','recall','fpr','prevented_loss','missed_loss']])}
{Y}what changes as the threshold rises?

## 5. Golden numbers (must match SQL, Excel and BI)
- Transactions: {golden['transactions']:,}
- Fraud count: {golden['fraud_count']:,}
- Total fraud loss: {golden['total_fraud_loss']:,.2f}
"""
write("week1_data_quality_report.md", w1)

# ------------------------------------------------------------------ week 2
rec = rd(S / "00_reconciliation.csv"); q1 = rd(S / "q1_followup_peak_rolling_hour.csv"); q2 = rd(S / "q2_volume_spikes.csv"); q3 = rd(S / "q3_peak_fraud_hours.csv")
q3e = q3[q3.significance.str.startswith("Elevated")] if q3 is not None else None
w2 = f"""# Week 2 - SQL Findings
(Result CSVs were produced by `scripts/sql_check_sqlite.py`; re-run the .sql files in PostgreSQL and replace them if your submission requires it.)

## 1. Reconciliation (must equal the golden numbers)
{md(rec, 2)}
## 2. Query 1 - top segments by peak rolling 3-hour fraud rate (txn_3h >= 100)
{md(q1.head(10) if q1 is not None else None, 6)}
{Y}top 3 segments, and why the weighted rate (frauds / transactions) is preferred over the average of hourly rates (give one real example from rolling_3h_avg_of_rates). Also explain RANGE vs ROWS.

## 3. Query 2 - volume spikes (>= 4x trailing 24h baseline)
{md(q2.head(30) if q2 is not None else None, 2)}
{Y}for EVERY flagged spike: genuine anomaly (spike vs same hour yesterday too) or normal morning ramp-up?

## 4. Query 3 - statistically elevated hours
{md(q3e)}
{Y}rate_rank vs loss_rank - is the top hour by rate also top by loss? Mention the Bonferroni threshold (3.08).

## 5. Query 2b (production variant)
{Y}two or three sentences on how you would add a calendar dense grid so zero-volume days count in the 30-day baseline.
"""
write("week2_sql_findings.md", w2)

# ------------------------------------------------------------------ week 3
leg, fra = txn.loc[txn.is_fraud == 0, "amount"], txn.loc[txn.is_fraud == 1, "amount"]
n0, n1, m0, m1, s0, s1 = len(leg), len(fra), leg.mean(), fra.mean(), leg.std(ddof=1), fra.std(ddof=1)
diff, se = m1 - m0, np.sqrt(s0**2 / n0 + s1**2 / n1); z = diff / se; zc = stats.norm.ppf(0.975)
p = 2 * stats.norm.sf(abs(z)); d = diff / np.sqrt(((n0-1)*s0**2 + (n1-1)*s1**2) / (n0+n1-2))
zt = pd.DataFrame({"item": ["n", "mean", "std dev", "median", "difference (fraud - legit)", "standard error", "Z", "Z critical (0.05)",
                            "p-value (two-tailed)", "95% CI lower", "95% CI upper", "Cohen's d"],
                   "legitimate": [n0, m0, s0, leg.median()] + [""] * 8,
                   "fraud": [n1, m1, s1, fra.median(), diff, se, z, zc, f"{p:.3e}" if p > 0 else "< 1e-300", diff - zc*se, diff + zc*se, d]})
def kp(t):
    m = txn.risk_score >= t; tp = int((m & (txn.is_fraud == 1)).sum()); n = int(m.sum())
    return {"risk score >=": t, "flagged": n, "precision": tp / n if n else 0, "recall": tp / txn.is_fraud.sum(),
            "loss captured": float(txn.loc[m & (txn.is_fraud == 1), "amount"].sum()), "loss missed": float(txn.loc[txn.is_fraud == 1, "amount"].sum() - txn.loc[m & (txn.is_fraud == 1), "amount"].sum())}
w3 = f"""# Week 3 - Statistical Findings

## 1. Two-tailed Z-test: fraud vs legitimate amount (matches Excel Z_Test sheet)
{md(zt, 4)}
{Y}a paragraph for a NON-technical manager (direction, size, confidence interval). Say "p < 0.000001", never "p = 0".

## 2. Mean vs median
{Y}compare fraud mean vs median and legit mean vs median; what does it mean for a rule designer (amount bands, not one cut-off)? Statistical vs business significance (Cohen's d).

## 3. Precision / recall / loss at risk-score thresholds 30, 50, 70 (Top50 KPI panel)
{md(pd.DataFrame([kp(30), kp(50), kp(70)]), 4)}
{Y}which threshold would you give the Fraud Operations team and why?
"""
write("week3_statistical_findings.md", w3)

# ------------------------------------------------------------------ final report outline
write("final_report_outline.md", f"""# Final Report outline (6-10 pages -> export to reports/final_report.pdf)
1. Executive summary (half a page) {Y}
2. Method overview {Y}data, features, leak-free modelling, SQL layer, Excel engine, dashboard
3. Key findings per week {Y}pull your own tables from the week reports
4. Recommended threshold with trade-offs {Y}use dashboard at 0.30 vs 0.50 (see reports/w4_kpi_reconciliation.md)
5. Limitations {Y}anonymised PCA features, 48-hour window, relative hour, synthetic segments, no merchant/timestamp
6. Next steps {Y}

Golden numbers: {golden['transactions']:,} transactions | {golden['fraud_count']:,} fraud | {golden['total_fraud_loss']:,.2f} fraud loss | best model: {golden['best_model']}
""")
