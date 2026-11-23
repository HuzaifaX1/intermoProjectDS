"""Builds excel/Fraud_Statistical_Analysis.xlsx from the Week 1 CSV outputs (Section 11 of the brief).

Sheets: Data (table tblTxn), Segments (tblSegment), Z_Test, Top50, Lists, Notes (+ Top50_Static).
All analysis cells are LIVE Excel formulas exactly as specified in the brief (LET, FILTER, SORT, TAKE,
HSTACK, XLOOKUP ...). Cached values are pre-filled from Python so the file also reads correctly in
viewers that do not recalculate; Excel for Microsoft 365 / Excel 2024 recalculates on open.

Usage:  python excel/build_workbook.py
Requires: pandas, numpy, scipy, xlsxwriter
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xlsxwriter
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "excel" / "Fraud_Statistical_Analysis.xlsx"

txn = pd.read_csv(PROC / "transactions_scored.csv")
seg = pd.read_csv(PROC / "segment_profile.csv")
golden = json.loads((PROC / "golden_numbers.json").read_text())

wb = xlsxwriter.Workbook(str(OUT), {"use_future_functions": True})
F = {
    "hdr": wb.add_format({"bold": True, "bg_color": "#1F3A5F", "font_color": "white", "border": 1}),
    "lab": wb.add_format({"bold": True}),
    "inp": wb.add_format({"bg_color": "#FFF2A8", "border": 1, "bold": True}),
    "num": wb.add_format({"num_format": "#,##0"}),
    "dec": wb.add_format({"num_format": "#,##0.0000"}),
    "money": wb.add_format({"num_format": "#,##0.00"}),
    "pval": wb.add_format({"num_format": "0.000000E+00"}),
    "pct": wb.add_format({"num_format": "0.000%"}),
    "pct1": wb.add_format({"num_format": "0.0%"}),
    "wrap": wb.add_format({"text_wrap": True, "valign": "top"}),
    "title": wb.add_format({"bold": True, "font_size": 14, "font_color": "#1F3A5F"}),
    "note": wb.add_format({"italic": True, "font_color": "#555555", "text_wrap": True, "valign": "top"}),
}

# ------------------------------------------------------------------------------------------------
# Data and Segments sheets (tables tblTxn / tblSegment)
# ------------------------------------------------------------------------------------------------
ws_data = wb.add_worksheet("Data")
ws_seg = wb.add_worksheet("Segments")
ws_z = wb.add_worksheet("Z_Test")
ws_top = wb.add_worksheet("Top50")
ws_lists = wb.add_worksheet("Lists")
ws_static = wb.add_worksheet("Top50_Static")
ws_notes = wb.add_worksheet("Notes")

ws_data.add_table(0, 0, len(txn), len(txn.columns) - 1, {
    "name": "tblTxn", "data": txn.values.tolist(), "style": "Table Style Light 1",
    "columns": [{"header": c} for c in txn.columns]})
ws_data.freeze_panes(1, 0)
ws_data.set_column(0, len(txn.columns) - 1, 16)

seg_out = seg.copy()
seg_out["risk_tier"] = seg_out["risk_tier"].astype(str)
ws_seg.add_table(0, 0, len(seg_out), len(seg_out.columns) - 1, {
    "name": "tblSegment", "data": seg_out.values.tolist(), "style": "Table Style Light 1",
    "columns": [{"header": c} for c in seg_out.columns]})
ws_seg.set_column(0, len(seg_out.columns) - 1, 18)

# ------------------------------------------------------------------------------------------------
# Python reference values (used for cached results and the Python cross-check column)
# ------------------------------------------------------------------------------------------------
leg = txn.loc[txn.is_fraud == 0, "amount"]
fra = txn.loc[txn.is_fraud == 1, "amount"]


def z_stats(a, b):
    """a = legitimate, b = fraud (Welch-style unpooled standard error, as in the brief)."""
    n0, n1 = len(a), len(b)
    m0, m1 = a.mean(), b.mean()
    s0, s1 = a.std(ddof=1), b.std(ddof=1)
    diff = m1 - m0
    se = np.sqrt(s0 ** 2 / n0 + s1 ** 2 / n1)
    z = diff / se
    zc = stats.norm.ppf(1 - 0.05 / 2)
    p_excel = 2 * (1 - stats.norm.cdf(abs(z)))      # exactly what the Excel formula computes
    p_exact = 2 * stats.norm.sf(abs(z))             # numerically precise (does not collapse to 0)
    d = diff / np.sqrt(((n0 - 1) * s0 ** 2 + (n1 - 1) * s1 ** 2) / (n0 + n1 - 2))
    return dict(n0=n0, n1=n1, m0=m0, m1=m1, s0=s0, s1=s1, med0=a.median(), med1=b.median(), diff=diff, se=se, z=z,
                zc=zc, p=p_excel, p_exact=p_exact, lo=diff - zc * se, hi=diff + zc * se, d=d,
                dec="Reject H0: mean amounts differ significantly" if p_excel < 0.05
                else "Fail to reject H0: no significant difference")


R = z_stats(leg, fra)
RL = z_stats(np.log1p(leg), np.log1p(fra))

# ------------------------------------------------------------------------------------------------
# Z_Test sheet (cell map identical to Section 11.2)
# ------------------------------------------------------------------------------------------------
ws = ws_z
ws.set_column("A:A", 38); ws.set_column("B:E", 22); ws.set_column("F:F", 70)
ws.write("A1", "Two-tailed Z-test: Fraud vs Legitimate transaction amount", F["title"])
# (the brief puts headers in B1/C1; the title sits in A1 so the layout of B:C is unchanged)
ws.write("B1", "Legitimate", F["hdr"]); ws.write("C1", "Fraud", F["hdr"]); ws.write("D1", "Python check (legit / fraud)", F["hdr"])
labels = {2: "Sample size n", 3: "Mean amount", 4: "Standard deviation", 5: "Median amount", 7: "Alpha (input)",
          8: "Difference in means (Fraud - Legit)", 9: "Standard error", 10: "Z statistic", 11: "Z critical (two-tailed)",
          12: "P-value (two-tailed)", 13: "95% CI lower", 14: "95% CI upper", 15: "Decision", 16: "Effect size (Cohen's d)"}
for r, t in labels.items():
    ws.write(f"A{r}", t, F["lab"])


def dyn(ws_, cell, formula, value, fmt=None):
    ws_.write_dynamic_array_formula(f"{cell}:{cell}", formula, fmt, value)


ws.write_formula("B2", "=COUNTIFS(tblTxn[is_fraud],0)", F["num"], R["n0"])
ws.write_formula("C2", "=COUNTIFS(tblTxn[is_fraud],1)", F["num"], R["n1"])
ws.write_formula("B3", "=AVERAGEIFS(tblTxn[amount],tblTxn[is_fraud],0)", F["money"], R["m0"])
ws.write_formula("C3", "=AVERAGEIFS(tblTxn[amount],tblTxn[is_fraud],1)", F["money"], R["m1"])
dyn(ws, "B4", "=STDEV.S(FILTER(tblTxn[amount],tblTxn[is_fraud]=0))", R["s0"], F["money"])
dyn(ws, "C4", "=STDEV.S(FILTER(tblTxn[amount],tblTxn[is_fraud]=1))", R["s1"], F["money"])
dyn(ws, "B5", "=MEDIAN(FILTER(tblTxn[amount],tblTxn[is_fraud]=0))", R["med0"], F["money"])
dyn(ws, "C5", "=MEDIAN(FILTER(tblTxn[amount],tblTxn[is_fraud]=1))", R["med1"], F["money"])
ws.write("B7", 0.05, F["inp"])
ws.write_formula("B8", "=C3-B3", F["money"], R["diff"])
ws.write_formula("B9", "=SQRT(B4^2/B2 + C4^2/C2)", F["dec"], R["se"])
ws.write_formula("B10", "=B8/B9", F["dec"], R["z"])
ws.write_formula("B11", "=NORM.S.INV(1-B7/2)", F["dec"], R["zc"])
ws.write_formula("B12", "=2*(1-NORM.S.DIST(ABS(B10),TRUE))", F["pval"], R["p"])
ws.write_formula("B13", "=B8-B11*B9", F["money"], R["lo"])
ws.write_formula("B14", "=B8+B11*B9", F["money"], R["hi"])
ws.write_formula("B15", '=IF(B12<B7,"Reject H0: mean amounts differ significantly","Fail to reject H0: no significant difference")', None, R["dec"])
ws.write_formula("B16", "=B8/SQRT(((B2-1)*B4^2+(C2-1)*C4^2)/(B2+C2-2))", F["dec"], R["d"])
# Python cross-check column (static numbers, for reconciliation only)
for row, (a, b) in {2: (R["n0"], R["n1"]), 3: (R["m0"], R["m1"]), 4: (R["s0"], R["s1"]), 5: (R["med0"], R["med1"])}.items():
    ws.write(f"D{row}", f"{a:,.4f} / {b:,.4f}")
for row, key in {8: "diff", 9: "se", 10: "z", 11: "zc", 13: "lo", 14: "hi", 16: "d"}.items():
    ws.write(f"D{row}", f"{R[key]:,.6f}")
ws.write("D12", f"{R['p']:.6e} (Excel formula)   |   precise: {R['p_exact']:.6e}")
ws.write("A18", "Hypotheses", F["lab"])
ws.write("A19", "H0: mean amount of fraud = mean amount of legitimate (two-tailed, alpha = 0.05). H1: the means differ.", F["note"])
ws.write("A20", "If B12 shows 0 write 'p < 0.000001' in your memo, never 'p = 0'. Interpretation is YOUR job - see Notes sheet.", F["note"])

# Stretch goal: repeat the test on LN(amount + 1)
ws.write("A22", "Stretch: same test on LN(amount + 1)", F["title"])
ws.write("B22", "Legitimate", F["hdr"]); ws.write("C22", "Fraud", F["hdr"])
ws.write("A23", "Mean of LN(amount+1)", F["lab"]); ws.write("A24", "Std dev of LN(amount+1)", F["lab"])
dyn(ws, "B23", "=AVERAGE(FILTER(LN(tblTxn[amount]+1),tblTxn[is_fraud]=0))", RL["m0"], F["dec"])
dyn(ws, "C23", "=AVERAGE(FILTER(LN(tblTxn[amount]+1),tblTxn[is_fraud]=1))", RL["m1"], F["dec"])
dyn(ws, "B24", "=STDEV.S(FILTER(LN(tblTxn[amount]+1),tblTxn[is_fraud]=0))", RL["s0"], F["dec"])
dyn(ws, "C24", "=STDEV.S(FILTER(LN(tblTxn[amount]+1),tblTxn[is_fraud]=1))", RL["s1"], F["dec"])
for row, t in {25: "Difference (Fraud - Legit)", 26: "Standard error", 27: "Z statistic", 28: "P-value (two-tailed)"}.items():
    ws.write(f"A{row}", t, F["lab"])
ws.write_formula("B25", "=C23-B23", F["dec"], RL["diff"])
ws.write_formula("B26", "=SQRT(B24^2/B2+C24^2/C2)", F["dec"], RL["se"])
ws.write_formula("B27", "=B25/B26", F["dec"], RL["z"])
ws.write_formula("B28", "=2*(1-NORM.S.DIST(ABS(B27),TRUE))", F["pval"], RL["p"])
ws.write("A30", "Optional: Analysis ToolPak z-Test: Two Sample for Means (see brief 11.2) should reproduce B10 and B12.", F["note"])

# ------------------------------------------------------------------------------------------------
# Lists sheet
# ------------------------------------------------------------------------------------------------
ws_lists.write_dynamic_array_formula("A1:A1", '=VSTACK("All",SORT(UNIQUE(tblTxn[risk_segment])))', None, "All")
ws_lists.set_column("A:A", 18)

# ------------------------------------------------------------------------------------------------
# Top50 sheet
# ------------------------------------------------------------------------------------------------
ws = ws_top
ws.set_column("A:A", 8); ws.set_column("B:J", 16); ws.set_column("L:L", 40); ws.set_column("M:M", 18)
ws.write("A1", "Top Suspicious Transactions engine", F["title"])
ws.write("A2", "Min risk score (0-100)", F["lab"]); ws.write("B2", 50, F["inp"])
ws.write("A3", "Risk segment", F["lab"]); ws.write("B3", "All", F["inp"])
ws.write("A4", "Rows to show", F["lab"]); ws.write("B4", 50, F["inp"])
ws.set_column("A:A", 24)
ws.data_validation("B2", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100,
                          "error_message": "Enter a risk score between 0 and 100."})
# The brief uses Source = Lists!$A$1#. A spill reference inside data validation is not portable, so an
# equivalent OFFSET/COUNTA range over the same spill is used (same result, works in every Excel version).
ws.data_validation("B3", {"validate": "list", "source": "=OFFSET(Lists!$A$1,0,0,COUNTA(Lists!$A$1:$A$200),1)"})
ws.data_validation("B4", {"validate": "integer", "criteria": "between", "minimum": 1, "maximum": 500,
                          "error_message": "Enter a whole number between 1 and 500."})
ws.write("A5", "Tip: Developer > Insert > Form Controls > Scroll Bar, Cell link $B$2 (min 0, max 100) gives a slider.", F["note"])
for c, h in zip("ABCDEFGHIJ", ["Rank", "Txn ID", "Hour of Day", "Segment", "Amount", "Risk Score", "Actual Fraud",
                                "Segment Risk Tier", "Segment Fraud Rate", "Priority"]):
    ws.write(f"{c}7", h, F["hdr"])

# Main engine (cell B8). LET variable names carry the _xlpm. prefix required by the file format.
LET = ("=LET(_xlpm.thr,$B$2,_xlpm.seg,$B$3,_xlpm.n,$B$4,"
       "_xlpm.segOK,IF(_xlpm.seg=\"All\",TRUE,tblTxn[risk_segment]=_xlpm.seg),"
       "_xlpm.keep,(tblTxn[risk_score]>=_xlpm.thr)*_xlpm.segOK,"
       "_xlpm.cols,HSTACK(tblTxn[txn_id],tblTxn[hour_of_day],tblTxn[risk_segment],tblTxn[amount],tblTxn[risk_score],tblTxn[is_fraud]),"
       "_xlpm.hits,FILTER(_xlpm.cols,_xlpm.keep,\"\"),"
       "_xlpm.ranked,SORT(_xlpm.hits,{5,4},{-1,-1}),"
       "IF(INDEX(_xlpm.hits,1,1)=\"\",\"No transactions meet the current filters\",TAKE(_xlpm.ranked,_xlpm.n)))")
ws.write_dynamic_array_formula("B8:B8", LET, None, "")
ws.write_dynamic_array_formula("A8:A8", '=IF(ISTEXT(B8),"",_xlfn.SEQUENCE(ROWS(_xlfn.ANCHORARRAY(B8))))', None, "")
ws.write_dynamic_array_formula("H8:H8", '=IF(ISTEXT(B8),"",_xlfn.XLOOKUP(INDEX(_xlfn.ANCHORARRAY(B8),0,3),tblSegment[risk_segment],tblSegment[risk_tier],"Unmapped"))', None, "")
ws.write_dynamic_array_formula("I8:I8", '=IF(ISTEXT(B8),"",_xlfn.XLOOKUP(INDEX(_xlfn.ANCHORARRAY(B8),0,3),tblSegment[risk_segment],tblSegment[fraud_rate],0))', F["pct"], "")
ws.write_dynamic_array_formula("J8:J8", '=IF(ISTEXT(B8),"",IF((INDEX(_xlfn.ANCHORARRAY(B8),0,5)>=80)*(_xlfn.ANCHORARRAY(H8)="High"),"P1 - Review now",IF(INDEX(_xlfn.ANCHORARRAY(B8),0,5)>=60,"P2 - Review today","P3 - Queue")))', None, "")

# KPI panel
def kpis(thr):
    m = txn.risk_score >= thr
    n, tp = int(m.sum()), int((m & (txn.is_fraud == 1)).sum())
    loss = float(txn.loc[m & (txn.is_fraud == 1), "amount"].sum())
    tot = int(txn.is_fraud.sum()); totloss = float(txn.loc[txn.is_fraud == 1, "amount"].sum())
    return dict(n=n, tp=tp, prec=tp / n if n else 0, rec=tp / tot, loss=loss, missed=totloss - loss, fp=n - tp)


K = kpis(50)
ws.write("L1", "KPI panel (live, responds to B2)", F["lab"])
rows = [("Transactions at or above threshold", '=COUNTIFS(tblTxn[risk_score],">="&$B$2)', K["n"], F["num"]),
        ("Of which actual fraud", '=COUNTIFS(tblTxn[risk_score],">="&$B$2,tblTxn[is_fraud],1)', K["tp"], F["num"]),
        ("Precision of the queue", "=IFERROR(M3/M2,0)", K["prec"], F["pct"]),
        ("Fraud captured (recall)", "=M3/SUM(tblTxn[is_fraud])", K["rec"], F["pct"]),
        ("Fraud loss captured", '=SUMIFS(tblTxn[amount],tblTxn[risk_score],">="&$B$2,tblTxn[is_fraud],1)', K["loss"], F["money"]),
        ("Fraud loss missed", "=SUMIFS(tblTxn[amount],tblTxn[is_fraud],1)-M6", K["missed"], F["money"]),
        ("False positives in queue", "=M2-M3", K["fp"], F["num"])]
for i, (lab, f, v, fm) in enumerate(rows, start=2):
    ws.write(f"L{i}", lab); ws.write_formula(f"M{i}", f, fm, v)

# Threshold table for the Week 3 memo: precision / recall / loss at 30, 50, 70 (live formulas)
ws.write("L11", "Score threshold", F["hdr"])
for c, h in zip("MNOPQ", ["Flagged", "Precision", "Recall", "Loss captured", "Loss missed"]):
    ws.write(f"{c}11", h, F["hdr"])
for i, thr in enumerate([30, 50, 70], start=12):
    k = kpis(thr)
    ws.write(f"L{i}", thr, F["inp"])
    ws.write_formula(f"M{i}", f'=COUNTIFS(tblTxn[risk_score],">="&$L{i})', F["num"], k["n"])
    ws.write_formula(f"N{i}", f'=IFERROR(COUNTIFS(tblTxn[risk_score],">="&$L{i},tblTxn[is_fraud],1)/M{i},0)', F["pct"], k["prec"])
    ws.write_formula(f"O{i}", f'=COUNTIFS(tblTxn[risk_score],">="&$L{i},tblTxn[is_fraud],1)/SUM(tblTxn[is_fraud])', F["pct"], k["rec"])
    ws.write_formula(f"P{i}", f'=SUMIFS(tblTxn[amount],tblTxn[risk_score],">="&$L{i},tblTxn[is_fraud],1)', F["money"], k["loss"])
    ws.write_formula(f"Q{i}", f'=SUMIFS(tblTxn[amount],tblTxn[is_fraud],1)-P{i}', F["money"], k["missed"])

# Conditional formatting (B8:J57) + colour scale on Risk Score + freeze panes
ws.conditional_format("B8:J57", {"type": "formula", "criteria": '=$H8="High"', "format": wb.add_format({"bg_color": "#F8D7DA"})})
ws.conditional_format("B8:J57", {"type": "formula", "criteria": "=$G8=1", "format": wb.add_format({"bold": True})})
ws.conditional_format("F8:F57", {"type": "3_color_scale", "min_color": "#FFFFFF", "mid_color": "#FCE4D6", "max_color": "#C00000"})
ws.freeze_panes(7, 0)

# Static copy of the default view (B2=50, All, 50 rows) computed in Python: proof for test case 1
st = txn[txn.risk_score >= 50].sort_values(["risk_score", "amount"], ascending=[False, False]).head(50)
ws_static.write("A1", "Static reference: what Top50 should show at B2=50, B3=All, B4=50 (computed in Python)", F["title"])
for j, h in enumerate(["txn_id", "hour_of_day", "risk_segment", "amount", "risk_score", "is_fraud"]):
    ws_static.write(2, j, h, F["hdr"])
for i, row in enumerate(st[["txn_id", "hour_of_day", "risk_segment", "amount", "risk_score", "is_fraud"]].itertuples(index=False), start=3):
    for j, v in enumerate(row):
        ws_static.write(i, j, v.item() if hasattr(v, "item") else v)
ws_static.set_column("A:F", 16)

# ------------------------------------------------------------------------------------------------
# Notes sheet: reconciliation + method notes
# ------------------------------------------------------------------------------------------------
ws = ws_notes
ws.set_column("A:A", 34); ws.set_column("B:D", 22); ws.set_column("E:E", 60)
ws.write("A1", "Reconciliation against the golden numbers (Notebook 02, Cell 5)", F["title"])
for c, h in zip("ABCD", ["Check", "Excel (live formula)", "Python golden number", "Match?"]):
    ws.write(f"{c}3", h, F["hdr"])
rec = [("Transactions", "=ROWS(tblTxn)", len(txn), golden["transactions"], F["num"]),
       ("Fraud count", "=SUM(tblTxn[is_fraud])", int(txn.is_fraud.sum()), golden["fraud_count"], F["num"]),
       ("Total fraud loss", "=SUMIFS(tblTxn[amount],tblTxn[is_fraud],1)", float(fra.sum()), golden["total_fraud_loss"], F["money"])]
for i, (lab, f, cached, g, fm) in enumerate(rec, start=4):
    ws.write(f"A{i}", lab)
    ws.write_formula(f"B{i}", f, fm, cached)
    ws.write(f"C{i}", g, fm)
    ws.write_formula(f"D{i}", f'=IF(ABS(B{i}-C{i})<0.01,"MATCH","CHECK")', None, "MATCH")
ws.write("A9", "Method notes", F["title"])
notes = [
    "Source: scored transactions (out-of-fold fraud probability from 5-fold stratified CV) from Notebook 02.",
    "Hour of day is RELATIVE to the start of the capture window, not a clock time.",
    "Z-test: two-tailed, unpooled (Welch-style) standard error, alpha 0.05 in Z_Test!B7. Large samples justify the normal approximation (CLT).",
    "Top50: threshold is a RISK SCORE (0-100) = fraud probability x 100. Priority P1 needs score >= 80 AND a High-tier segment.",
    "Data validation: B3 uses an OFFSET range over Lists!A1# instead of the spill operator for portability.",
    "Requires Excel for Microsoft 365 / Excel 2024 (LET, FILTER, SORT, TAKE, HSTACK, VSTACK, XLOOKUP, dynamic arrays).",
    "Write your interpretation below (own words): mean vs median, direction, confidence interval, effect size.",
]
for i, t in enumerate(notes, start=10):
    ws.merge_range(f"A{i}:E{i}", t, F["wrap"])
ws.write("A18", "My interpretation (to be written by you):", F["lab"])
wb.close()
print("wrote", OUT.relative_to(ROOT), f"({OUT.stat().st_size / 1e6:.1f} MB)")
print("Python Z-test: z =", round(R["z"], 3), "| p(excel formula) =", R["p"], "| p(precise) =", R["p_exact"])
