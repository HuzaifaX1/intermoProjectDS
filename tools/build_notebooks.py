"""Builds + executes the 6 notebooks.   python -m tools.build_notebooks"""
import sys, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
from tools.nb_engine import build

SETUP = '''
import sys, os, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, os.getcwd())
import pandas as pd, numpy as np, matplotlib.pyplot as plt, seaborn as sns
sns.set_theme(style="whitegrid", palette=["#E50914","#221F1F","#B81D24","#564D4D","#F5F5F1"])
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
from src.utils.config import PROCESSED, RAW, REPORTS
'''

# ------------------------------------------------------------------ 01
nb1 = [
("md", "# 01 · Data cleaning\nNetflix Customer Intelligence & AI Analytics Copilot  \nGoal: understand the raw data, document every quality problem, and show the cleaned data is analysis-ready."),
("code", SETUP),
("md", "## 1. Raw tables at a glance"),
("code", '''
tables = ["customers","subscription_plans","subscriptions","content","viewing_activity","payments","support_tickets","customer_feedback","churn_labels"]
raw = {t: pd.read_csv(RAW/f"{t}.csv") for t in tables}
pd.DataFrame({t: {"rows": len(d), "columns": d.shape[1], "missing cells": int(d.isna().sum().sum()), "duplicate rows": int(d.duplicated().sum())} for t, d in raw.items()}).T
'''),
("md", "## 2. Data-quality issues found (and what was done about each)"),
("code", '''
import json
rep = json.loads((REPORTS/"data_quality_report.json").read_text())
rows = [
 ("customers","exact duplicate rows", rep["customers"]["duplicate_rows_removed"], "dropped (customer_id verified unique afterwards)"),
 ("customers","country spelled many ways (USA/US/UK/IN/...) + missing", rep["customers"]["country_missing_raw"], "standardised to 20 countries; missing imputed from modal login_location"),
 ("customers","implausible age (<13 or >100) + missing", rep["customers"]["age_missing_total"], "set null -> median by customer_segment + age_was_missing flag"),
 ("customers","state_or_region 100% blank", 8048, "column dropped"),
 ("viewing_activity","device_type spelling variants / missing", rep["viewing_activity"]["device_missing"], "standardised; missing -> customer's modal device"),
 ("viewing_activity","watch-time outliers (500-900 min)", rep["viewing_activity"]["watch_outliers_capped"], f"winsorised at Q3+3*IQR = {rep['viewing_activity']['watch_cap_minutes']} min + flag"),
 ("viewing_activity","session shorter than watch time", rep["viewing_activity"]["session_lt_watch_fixed"], "session raised to watch time (logical consistency)"),
 ("payments","amount anomalies (zero / inflated / prorated)", rep["payments"]["amount_anomalies_total"], "zero+inflated restored to expected price; prorated kept; all flagged"),
 ("payments","subscription_id missing -> resolved by date window", rep["payments"]["subscription_matched_by_window"], "matched to the subscription covering payment_date"),
 ("support_tickets","malformed ticket_date", rep["support_tickets"]["invalid_dates"], "set NULL (no invented dates) + ticket_date_valid flag"),
 ("customer_feedback","sentiment_label disagrees with rating", rep["customer_feedback"]["sentiment_label_disagrees_with_rating"], "sentiment_validated derived from rating; both kept"),
 ("subscriptions","old 'Plan Changed' rows carry NEW plan's price", rep["subscriptions"]["monthly_price_differs_from_plan_catalog"], "kept as charged; flagged price_matches_plan; plan derived from price"),
]
pd.DataFrame(rows, columns=["table","issue","records affected","treatment"])
'''),
("code", '''
print("Referential integrity (orphan rows):", rep["referential_integrity"])
print("Customers without a churn label:", rep["customers_without_churn_label"])
'''),
("md", "## 3. A closer look at three issues"),
("code", '''
fig, ax = plt.subplots(1, 3, figsize=(15, 3.8))
rv = raw["viewing_activity"]; vc = pd.read_csv(PROCESSED/"viewing_activity.csv")
ax[0].hist(rv.watch_duration_minutes, bins=80, color="#E50914"); ax[0].set_yscale("log"); ax[0].set_title("Raw watch minutes (log y) - long tail of outliers")
ax[1].hist(vc.watch_duration_minutes, bins=60, color="#221F1F"); ax[1].set_title("After winsorising")
pr = raw["payments"]; ax[2].hist(pr.amount.clip(upper=60), bins=60, color="#B81D24"); ax[2].set_title("Raw payment amounts (clipped at 60)")
plt.tight_layout()
'''),
("code", '''
raw["customers"].country.value_counts(dropna=False).head(25)
'''),
("md", "## 4. Cleaned data: universe & basic shape"),
("code", '''
C = {t: pd.read_csv(PROCESSED/f"{t}.csv") for t in tables}
feat = pd.read_csv(PROCESSED/"customer_features.csv")
print("customers:", len(C["customers"]), "| churn rate:", round(C["churn_labels"].churned.mean()*100, 2), "%")
print("viewing:", C["viewing_activity"].viewing_date.min(), "->", C["viewing_activity"].viewing_date.max())
print("payments:", C["payments"].payment_date.min(), "->", C["payments"].payment_date.max())
print("churn dates:", C["churn_labels"].churn_date.min(), "->", C["churn_labels"].churn_date.max())
'''),
("md", "## 5. Data caveats that shaped later decisions\n* **Synthetic behaviour:** viewing and payments continue *after* `churn_date` for churned customers, and viewing volume roughly doubles in May-Jun 2026. Features are therefore computed at the snapshot date; `churn_date`, `subscription_status` and `cancellation_*` are never predictors.  \n* **Subscriptions:** the old row of a plan change carries the new plan's price; plan is derived from the price actually charged.  \n\nFull list: `docs/DATA_CAVEATS.md`. Continue with notebook 02 (exploratory analysis)."),
]

nb1b = [
("md", "# 02 · Exploratory data analysis (28 visualisations)\nAll figures are generated by `python -m src.eda` into `reports/figures/eda/` and shown here with the findings they support. Covers every item of the PRD EDA list: customer mix, plans & revenue, cancellations over time/by plan, watch/completion/device, churn by country/plan/tenure/engagement tier/payment failures/tickets, ticket trends, complaint categories vs CSAT."),
("code", SETUP),
("code", '''
from src import eda
import matplotlib.image as mpimg
titles = [t for t, _ in eda.REG]
def show(ids, ncols=2, w=7.2):
    n = len(ids); nrows = -(-n // ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(w*ncols, w*0.62*nrows)); axes = np.array(axes).reshape(-1)
    for a in axes: a.axis("off")
    for a, i in zip(axes, ids):
        a.imshow(mpimg.imread(eda.OUT/f"{i:02d}.png")); a.set_title(f"[{i:02d}] {titles[i-1]}", fontsize=9)
    plt.tight_layout()
print(len(titles), "figures:"); print("\\n".join(f"{i:02d}  {t}" for i, t in enumerate(titles, 1)))
'''),
("md", "## A. Customer base"), ("code", "show([1,2,3,4])"),
("md", "## B. Plans & revenue"), ("code", "show([5,6])"),
("md", "## C. Cancellations over time and by plan"), ("code", "show([7,8,9])"),
("md", "## D. Engagement: watch time, completion, devices, genres"), ("code", "show([10,11,12,13,14,15])"),
("md", "## E. Who churns? (country, plan, tenure, engagement tier, payment failures, tickets)"), ("code", "show([16,17,18,19,20,21])"),
("md", "## F. Support & feedback"), ("code", "show([22,23,24,25,26,27])"),
("md", "## G. Correlations"), ("code", "show([28], ncols=1, w=8)"),
("md", "## Findings (each verified against the data)\n"
       "* **Engagement is the clearest behavioural signal:** churn falls from ~33% in the lowest decile of last-60-day watch time to ~12% in the highest.  \n"
       "* **Billing friction:** churn is ~20% for customers with no failed payments, ~31% at 10-20% failure rate and ~49% above 20%.  \n"
       "* **Support experience:** churn ~33% for average CSAT <= 2 vs ~17% for CSAT 4-5; more tickets -> higher churn (22% at 1 ticket, 39-40% at 4-5).  \n"
       "* **Tenure:** customers under ~2 years churn ~29-30% vs ~22% for 4+ years.  \n"
       "* **Caveats:** viewing volume jumps in May-Jun 2026 and churn dates only exist from Oct-2025, so the *time trends* (figs 07, 08, 15) partly reflect how the data was generated - see docs/DATA_CAVEATS.md."),
]

# ------------------------------------------------------------------ 02
nb2 = [
("md", "# 03 · Feature engineering\nOne row per customer, computed **as of the snapshot date (2026-06-30)**. No label-derived column is used as a predictor."),
("code", SETUP),
("code", '''
from src.features.build_features import build
f = build()
print(f.shape)
f.head(3).T
'''),
("md", "## Feature groups"),
("code", '''
groups = {
 "profile": ["age","gender","country","acquisition_channel","customer_segment","preferred_language","customer_tenure_days"],
 "subscription": ["current_plan","monthly_price","auto_renew","plan_changes"],
 "engagement": ["total_sessions","total_watch_minutes","avg_watch_time_per_session","avg_completion_pct","distinct_titles","genre_diversity","n_devices","mobile_share","long_session_share","days_since_last_activity","login_frequency","active_months","months_active_last6"],
 "trend / recency": ["monthly_watch_trend","watch_recent_vs_prior_ratio","watch_last_14d","watch_last_30d","watch_last_60d","watch_last_90d","sessions_last_60d"],
 "payments": ["payment_attempts","failed_payment_count","failed_payment_rate","failed_payments_90d","failed_in_last3_payments","billing_anomaly_count","n_payment_methods"],
 "support / feedback": ["support_ticket_count","avg_customer_satisfaction","low_csat_ticket_count","avg_resolution_hours","unresolved_ticket_count","billing_ticket_share","high_priority_ticket_count","tickets_last_90d","feedback_count","avg_feedback_rating","negative_feedback_share"],
 "composite": ["engagement_score"],
}
pd.Series({k: len(v) for k, v in groups.items()}, name="n features")
'''),
("md", "### Features added beyond the brief\n`watch_recent_vs_prior_ratio`, `watch_last_14d/60d`, `sessions_last_60d`, `genre_diversity`, `mobile_share`, `long_session_share`, `failed_in_last3_payments`, `billing_ticket_share`, `billing_anomaly_count`, `n_payment_methods`, `months_active_last6` - the 60-day windows came directly from the EDA (churn signal is concentrated in recent weeks)."),
("md", "## Univariate signal check (ROC-AUC of each feature alone)"),
("code", '''
from sklearn.metrics import roc_auc_score
num = f.select_dtypes("number").drop(columns=["churned","customer_lifetime_value"])
auc = pd.Series({c: roc_auc_score(f.churned, num[c]) for c in num}); auc = (auc-0.5).abs().add(0.5).sort_values(ascending=False)
auc.head(15)[::-1].plot.barh(figsize=(7,5), color="#E50914"); plt.title("Strongest single features (AUC folded above 0.5)"); plt.tight_layout()
'''),
("md", "## Leakage audit\nExcluded from every model: `churned` (target), `churn_date`, `churn_reason`, `subscription_status`, `cancellation_*`, the last subscription's end date.  \n`customer_lifetime_value` is excluded from the churn model (and payment-derived columns from the CLV model)."),
("code", '''
from src.models.common import CHURN_EXCLUDE, CLV_EXCLUDE
print("churn model drops:", CHURN_EXCLUDE); print("CLV model drops  :", CLV_EXCLUDE)
print("missing values left in feature table:", int(f.isna().sum().sum()))
'''),
]

# ------------------------------------------------------------------ 03
nb3 = [
("md", "# 04 · Churn prediction\nModel comparison -> tuning -> calibration -> business threshold. All numbers below are read from the artefacts produced by `python -m src.models.churn`."),
("code", SETUP),
("code", '''
import json
m = json.loads((REPORTS/"churn_metrics.json").read_text())
cmp = pd.read_csv(PROCESSED/"churn_model_comparison.csv", index_col=0)
cmp
'''),
("code", '''
print("final model :", m["final_model"]); print("best params :", m["best_params"])
pd.Series({k: round(m[k], 4) for k in ["accuracy","precision","recall","f1","roc_auc","pr_auc","brier","top_decile_lift","threshold"]}, name="test set")
'''),
("md", "### Reading the numbers honestly\n* ROC-AUC ~0.65 is modest: this label is noisy and behaviour explains it only partly.  \n* The useful statement is **ranking quality**: the top-scored decile churns at ~44% vs a 25% base rate (lift ~1.8x).  \n* Accuracy is not the right metric for 25% churn; precision/recall and a business-driven threshold are."),
("code", '''
from IPython_display_stub import show
''' if False else '''
fig = plt.figure(figsize=(15, 4))
import matplotlib.image as mpimg
for i, n in enumerate(["churn_roc","churn_pr","churn_confusion"]):
    ax = fig.add_subplot(1, 3, i+1); ax.imshow(mpimg.imread(REPORTS/"figures"/f"{n}.png")); ax.axis("off")
plt.tight_layout()
'''),
("md", "## Threshold: from probability to action\nThe threshold is chosen on **out-of-fold training predictions** (never on the test set) by maximising expected retention value subject to team capacity.  \nAssumptions are explicit and editable at the top of `src/models/churn.py`."),
("code", '''
print(m["business_assumptions"])
thr = pd.read_csv(PROCESSED/"churn_threshold_analysis.csv")
thr[thr.threshold.isin([0.2,0.25,0.3,0.35,0.4,0.45,0.5])].round(3)
'''),
("code", '''
img = plt.imread(REPORTS/"figures"/"churn_threshold.png"); plt.figure(figsize=(9,5)); plt.imshow(img); plt.axis("off")
'''),
("md", "## Drivers (permutation importance on the test set)"),
("code", '''
imp = pd.read_csv(PROCESSED/"churn_feature_importance.csv", index_col=0).auc_drop
imp.head(12)[::-1].plot.barh(figsize=(7,5), color="#E50914"); plt.xlabel("drop in test ROC-AUC when shuffled"); plt.tight_layout()
'''),
("md", "## Calibration\nProbabilities are calibrated (sigmoid) so a score of 0.4 really means ~40% - required for expected-value targeting and for the copilot's explanations."),
("code", '''
plt.figure(figsize=(5,5)); plt.imshow(plt.imread(REPORTS/"figures"/"churn_calibration.png")); plt.axis("off")
'''),
("md", "## Score distribution & risk bands"),
("code", '''
sc = pd.read_csv(PROCESSED/"churn_scores.csv").merge(pd.read_csv(PROCESSED/"customer_features.csv")[["customer_id","churned"]], on="customer_id")
print(sc.groupby("risk_band", observed=True).agg(customers=("churned","size"), actual_churn_rate=("churned","mean")).round(3))
sc.churn_probability.plot.hist(bins=40, figsize=(7,3.5), color="#E50914"); plt.title("Out-of-fold churn probability"); plt.tight_layout()
'''),
]

# ------------------------------------------------------------------ 04
nb4 = [
("md", "# 05 · Customer segmentation (K-Means)"),
("code", SETUP),
("md", "## K-Means segmentation"),
("code", '''
import json
sm = json.loads((REPORTS/"segmentation_metrics.json").read_text())
print("chosen K:", sm["K"]); pd.DataFrame({"silhouette": sm["silhouette_by_k"], "inertia": sm["inertia_by_k"]}).round(3)
'''),
("code", '''
plt.figure(figsize=(10,4)); plt.imshow(plt.imread(REPORTS/"figures"/"seg_k_selection.png")); plt.axis("off")
'''),
("md", "Silhouette is low and nearly flat (0.11-0.16): behavioural data forms a **continuum**, not separate islands. K was chosen for actionability (largest K within 0.01 of the best silhouette, between 4 and 7). That is a judgement call and is stated as such."),
("code", '''
prof = pd.read_csv(PROCESSED/"segment_profiles.csv"); prof
'''),
("code", '''
fig = plt.figure(figsize=(14,5)); a = fig.add_subplot(1,2,1); a.imshow(plt.imread(REPORTS/"figures"/"seg_heatmap.png")); a.axis("off")
b = fig.add_subplot(1,2,2); b.imshow(plt.imread(REPORTS/"figures"/"seg_pca.png")); b.axis("off"); plt.tight_layout()
'''),
("md", "## Value x risk preview\nCLV and churn risk are combined in notebook 06."),
]

nb4b = [
("md", "# 06 · Customer lifetime value (regression)"),
("code", SETUP),
("code", '''
clv = pd.read_csv(PROCESSED/"clv_model_comparison.csv", index_col=0); clv
'''),
("md", "**Honest reading:** CLV (sum of successful payments) is mostly *tenure x price*, and the naive baseline already reaches R^2 ~0.96. The ML model (no payment-derived inputs) adds a small lift (R^2 ~0.98, MAE roughly 20% lower). The business use is the value tier for prioritising retention, not forecasting accuracy."),
("code", '''
fig = plt.figure(figsize=(13,4.5)); a = fig.add_subplot(1,2,1); a.imshow(plt.imread(REPORTS/"figures"/"clv_actual_vs_pred.png")); a.axis("off")
b = fig.add_subplot(1,2,2); b.imshow(plt.imread(REPORTS/"figures"/"clv_importance.png")); b.axis("off"); plt.tight_layout()
'''),
("md", "## Value x risk matrix - where retention money should go"),
("code", '''
s = pd.read_csv(PROCESSED/"customer_features.csv").merge(pd.read_csv(PROCESSED/"churn_scores.csv"), on="customer_id")
a = s[s.churned==0].assign(value=lambda d: pd.qcut(d.customer_lifetime_value.rank(method="first"), 4, labels=["Q4 low","Q3","Q2","Q1 high"]))
pd.crosstab(a.value, a.risk_band)
'''),
]

# ------------------------------------------------------------------ 05
nb5 = [
("md", "# 07 · SQL analytics - 37 business questions\nExecuted against the cleaned database (SQLite build; the PostgreSQL version is `database/sql_business_questions.sql`)."),
("code", SETUP),
("code", '''
import sqlite3
from database import sql_builder as b
con = sqlite3.connect("database/netflix_ci.db")
def Q(n): return pd.read_sql(b.sqlite_query(n), con)
print(len(b.Q), "queries; sections A (15 intermediate), B (12 advanced), C (10 expert)")
'''),
("md", "## Selected results (all 37 are executed in `reports/sql_results.md`)"),
("md", "**Q03 overall churn rate**"), ("code", "Q(3)"),
("md", "**Q04 channel volume & churn**"), ("code", "Q(4)"),
("md", "**Q16 plans ranked by recurring revenue (RANK)**"), ("code", "Q(16)"),
("md", "**Q20 cohort retention (1/3/6 months)**"), ("code", "Q(20).head(12)"),
("md", "**Q21 top-5 countries by churn (DENSE_RANK)**"), ("code", "Q(21)"),
("md", "**Q24 monthly churn rate (last 12 months)**"), ("code", "Q(24)"),
("md", "**Q26 lifetime-spend quartiles (NTILE)**"), ("code", "Q(26)"),
("md", "**Q34 plan-migration paths & churn by direction**"), ("code", "Q(34)"),
("md", "**Q35 WAU / MAU stickiness**"), ("code", "Q(35)"),
("md", "**Q37 customer health score (top risk)**"), ("code", "Q(37).head(10)"),
("md", "## Run every query & check status"),
("code", '''
import time
rows = []
for n, tier, title, text, _ in b.Q:
    t0 = time.time(); df = Q(n); rows.append((f"Q{n:02d}", tier, title, len(df), round(time.time()-t0, 2)))
pd.DataFrame(rows, columns=["id","tier","title","rows","seconds"])
'''),
("md", "## Query plan sanity (indexes)\nAnalytic workloads hit `viewing_activity` (66k rows) and `payments` (110k rows) - indexes on customer_id and dates are in `schema.sql`."),
("code", '''
pd.read_sql("EXPLAIN QUERY PLAN SELECT * FROM payments WHERE customer_id='CUST000001'", con)
'''),
]

# ------------------------------------------------------------------ 06
nb6 = [
("md", "# 08 · AI Analytics Copilot - capability demo\nRuns in **offline template mode** unless `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` is set. Every capability is shown with its safety behaviour."),
("code", SETUP),
("code", '''
from src.llm.llm_client import LLMClient
from src.llm import text_to_sql, sql_guard, explainer, reports, rca, orchestrator
from src.llm.rag import Retriever, answer as rag_answer
from src.database import db
client = LLMClient(); print("LLM mode:", client.label)
'''),
("md", "## 1 · Text-to-SQL"),
("code", '''
r = text_to_sql.ask("What is the churn rate by country?", client)
print(r["answer"]); print(r["sql"]); r["df"].head(6)
'''),
("md", "### Safety validator - dangerous / hallucinated SQL is blocked *before* execution"),
("code", '''
sch = db.schema()
tests = ["DROP TABLE customers", "SELECT 1; DELETE FROM customers", "UPDATE customers SET age = 1", "WITH x AS (SELECT 1) DELETE FROM customers",
         "SELECT * FROM users", "SELECT salary FROM customers", "SELECT * FROM customers LIMIT 3"]
pd.DataFrame([(t, sql_guard.validate(t, sch).ok, "; ".join(sql_guard.validate(t, sch).errors)) for t in tests], columns=["sql","allowed","reason"])
'''),
("code", '''
# even if the validator were bypassed, the connection itself is read-only:
try:
    with db.connect() as c: c.execute("DELETE FROM customers")
except Exception as e: print("write attempt ->", e)
'''),
("md", "## 2 · RAG over support tickets & feedback"),
("code", '''
R = Retriever()
out = rag_answer("customers complaining about buffering and video quality", R, client)
print(out["answer"]); out["records"][["doc_id","source","category","rating","text"]].head(5)
'''),
("md", "## 3 · Churn-prediction explanation"),
("code", '''
sc = pd.read_csv(PROCESSED/"churn_scores.csv").sort_values("churn_probability", ascending=False)
cid = sc.customer_id.iloc[0]
ex = explainer.explain_customer(cid); print(explainer.narrate(ex, client)[0]); pd.DataFrame(ex["drivers"])
'''),
("md", "## 4 · Retention recommendation"),
("code", '''
print(explainer.retention_recommendation(cid, client)["recommendation"])
'''),
("md", "## 5 · Automated business report"),
("code", '''
rep = reports.generate_report("monthly", client); print(rep["markdown"][:2600])
'''),
("md", "## 6 · Root-cause analysis"),
("code", '''
r = rca.investigate("United States", "2026-05", client); print(r["explanation"]); pd.DataFrame(r["steps"])[["step","rows"]]
'''),
("md", "## 7 · Anti-hallucination check\nNarratives from an LLM are rejected if they contain a number that is not in the computed facts:"),
("code", '''
from src.llm.grounding import ungrounded_numbers
facts = {"churn_rate": 24.89, "customers": 8000}
print(ungrounded_numbers("Churn is 24.89% across 8000 customers.", facts))
print(ungrounded_numbers("Churn is 31.5% across 8000 customers.", facts))
'''),
("md", "## 8 · Routing"),
("code", '''
qs = ["Why did churn spike in India?", "Generate a quarterly report", "What are customers complaining about?", "Why is CUST004701 at risk?", "Revenue by plan"]
pd.DataFrame([(q, orchestrator.route(q, client)) for q in qs], columns=["question","intent"])
'''),
]

if __name__ == "__main__":
    out = ROOT / "notebooks"; out.mkdir(exist_ok=True)
    for name, cells in [("01_data_cleaning", nb1), ("02_exploratory_analysis", nb1b), ("03_feature_engineering", nb2), ("04_churn_prediction", nb3),
                        ("05_customer_segmentation", nb4), ("06_clv_prediction", nb4b), ("07_sql_analytics", nb5), ("08_ai_copilot_demo", nb6)]:
        build(cells, str(out / f"{name}.ipynb"))
