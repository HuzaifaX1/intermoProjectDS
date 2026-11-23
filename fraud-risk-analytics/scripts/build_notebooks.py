"""Generates notebooks/01_data_preparation.ipynb and notebooks/02_risk_scoring.ipynb.

The code cells follow the project brief (Sections 9.1 and 9.2) and add the evidence plots the
brief asks for. Run:  python scripts/build_notebooks.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


def notebook(cells):
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                         "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


# ----------------------------------------------------------------------------------------------
# NOTEBOOK 01
# ----------------------------------------------------------------------------------------------
nb1 = [
md("""
# 01 - Data Preparation (Week 1)
Visa Payments Risk & Fraud Analytics capstone. This notebook covers the four required tasks:
1. Load the dataset and audit it, 2. engineer hour-based time features, 3. RobustScaler on Amount and Time, 4. SMOTE on training data only.

**Rule 1: split first, then fit.** The scaler and SMOTE are fitted on training data only.
"""),
code("""
# 01_data_preparation.ipynb | Cell 1 - Environment setup
import json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import matplotlib
import matplotlib.pyplot as plt
from sklearn.cluster import MiniBatchKMeans
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import RobustScaler

sys.path.append(str(Path("../src").resolve()))
try:
    from imblearn.over_sampling import SMOTE          # official library (recommended)
except ImportError:
    from smote_lite import SMOTE                      # local fallback with the same behaviour
    print("imbalanced-learn not found - using src/smote_lite.py")

pd.set_option("display.float_format", "{:,.4f}".format)
RANDOM_STATE = 42
RAW_FILE = Path(os.environ.get("FRAUD_RAW_FILE", "../data/raw/creditcard.csv"))
OUT_DIR = Path(os.environ.get("FRAUD_OUT_DIR", "../data/processed"))
MODEL_DIR = Path("../models")
SHOT_DIR = Path("../reports/screenshots")
for d in (OUT_DIR, MODEL_DIR, SHOT_DIR):
    d.mkdir(parents=True, exist_ok=True)
V_COLS = [f"V{i}" for i in range(1, 29)]
# STRICT = True enforces the published dataset checks (Section 5.2). Only a dry run on the
# synthetic stand-in file switches it off (FRAUD_SMOKE_TEST=1).
STRICT = os.environ.get("FRAUD_SMOKE_TEST") != "1"
"""),
md("### Cell 2 - Task 1: load the dataset"),
code("""
# Cell 2 - Load and reduce memory
df = pd.read_csv(RAW_FILE)
# PCA components do not need float64 precision; Amount and Time stay float64
df[V_COLS] = df[V_COLS].astype("float32")
df["Class"] = df["Class"].astype("int8")
print(f"Rows: {len(df):,} | Columns: {df.shape[1]}")
print(f"Memory: {df.memory_usage(deep=True).sum() / 1e6:,.1f} MB")
if STRICT:
    assert df.shape == (284_807, 31), "Unexpected shape - re-download creditcard.csv"
else:
    print("WARNING: dry-run mode, published sanity checks are skipped")
df.head()
"""),
md("### Cell 3 - Data quality audit"),
code("""
# Cell 3 - Data quality audit (saved later as JSON evidence)
audit = {
    "rows_raw": int(len(df)),
    "missing_values": int(df.isna().sum().sum()),
    "duplicate_rows": int(df.duplicated().sum()),
    "fraud_rows": int(df["Class"].sum()),
    "fraud_rate_pct": round(float(df["Class"].mean()) * 100, 4),
    "zero_amount_rows": int((df["Amount"] == 0).sum()),
    "max_amount": float(df["Amount"].max()),
    "time_span_hours": round(float(df["Time"].max()) / 3600, 2),
}
print(json.dumps(audit, indent=2))
if STRICT:
    assert audit["fraud_rows"] == 492 and audit["missing_values"] == 0, "Sanity check failed (Section 5.2)"
# Amount profile by class: compare mean AND median (skew matters)
amount_profile = df.groupby("Class")["Amount"].describe(percentiles=[.5, .9, .99])
amount_profile
"""),
md("### Cell 4 - Remove duplicates and add a transaction key"),
code("""
# Cell 4 - De-duplicate and create a stable primary key
before = len(df)
fraud_before = int(df["Class"].sum())
df = df.drop_duplicates().reset_index(drop=True)
audit["duplicates_removed"] = before - len(df)
audit["rows_clean"] = int(len(df))
audit["fraud_rows_clean"] = int(df["Class"].sum())
audit["fraud_rows_removed_as_duplicates"] = fraud_before - audit["fraud_rows_clean"]
df.insert(0, "txn_id", np.arange(1, len(df) + 1, dtype="int64"))
print(f"Removed {audit['duplicates_removed']:,} duplicates -> {len(df):,} rows "
      f"({audit['fraud_rows_removed_as_duplicates']} of them fraud)")
"""),
md("""
### Cell 5 - Task 2: time features
`Time` is seconds since the first transaction, **not** a clock time. Hour_of_Day is therefore *relative to the start of the capture window*.
"""),
code("""
# Cell 5 - Convert seconds elapsed into hour-based features
df["Hour_Index"] = (df["Time"] // 3600).astype("int16")        # 0..47 absolute hour in window
df["Hour_of_Day"] = (df["Hour_Index"] % 24).astype("int8")     # 0..23 relative hour of day
df["Day_Index"] = (df["Time"] // 86400).astype("int8")         # 0 = day 1, 1 = day 2
# Cyclical encoding so the model understands hour 23 is next to hour 0
df["Hour_Sin"] = np.sin(2 * np.pi * df["Hour_of_Day"] / 24).astype("float32")
df["Hour_Cos"] = np.cos(2 * np.pi * df["Hour_of_Day"] / 24).astype("float32")

hourly = (df.groupby("Hour_of_Day")["Class"].agg(txns="size", frauds="sum", fraud_rate="mean"))
hourly["fraud_rate_pct"] = hourly["fraud_rate"] * 100

fig, ax1 = plt.subplots(figsize=(9, 4))
ax1.bar(hourly.index, hourly["txns"], color="#b9bfc9", label="Transactions")
ax1.set_xlabel("Hour relative to start of capture window"); ax1.set_ylabel("Transactions")
ax2 = ax1.twinx()
ax2.plot(hourly.index, hourly["fraud_rate_pct"], color="#b3122b", marker="o", label="Fraud rate %")
ax2.set_ylabel("Fraud rate (%)")
plt.title("Volume and fraud rate by relative hour of day"); fig.tight_layout()
fig.savefig(SHOT_DIR / "w1_hourly_volume_vs_fraud_rate.png", dpi=130); plt.show()
hourly
"""),
code("""
# EDA - Amount distribution by class (log scale because of heavy right skew)
fig, ax = plt.subplots(figsize=(6, 4))
ax.boxplot([df.loc[df.Class == 0, "Amount"] + 1, df.loc[df.Class == 1, "Amount"] + 1], showfliers=True)
ax.set_xticks([1, 2]); ax.set_xticklabels(["Legitimate", "Fraud"])
ax.set_yscale("log"); ax.set_ylabel("Amount + 1 (log scale)"); ax.set_title("Amount by class")
fig.tight_layout(); fig.savefig(SHOT_DIR / "w1_amount_by_class.png", dpi=130); plt.show()
"""),
md("""
### Cell 6 - Behavioural Risk Segments
K-Means with 20 clusters on V1-V28. **Class is not used**, so the segment carries no label leakage.
"""),
code("""
# Cell 6 - Behavioural Risk Segments (entity for segment-level analysis)
kmeans = MiniBatchKMeans(n_clusters=20, batch_size=4096, n_init=10, random_state=RANDOM_STATE)
seg_id = kmeans.fit_predict(df[V_COLS])
df["Risk_Segment"] = ["BRS-" + str(i + 1).zfill(2) for i in seg_id]
joblib.dump(kmeans, MODEL_DIR / "segment_kmeans.joblib")
(df.groupby("Risk_Segment")
   .agg(txns=("txn_id", "size"), frauds=("Class", "sum"), avg_amount=("Amount", "mean"))
   .assign(fraud_rate_pct=lambda t: t["frauds"] / t["txns"] * 100)
   .sort_values("fraud_rate_pct", ascending=False))
"""),
code("""
# Stretch goal: justify k = 20 with an elbow plot and silhouette score on a 20,000-row sample
from sklearn.metrics import silhouette_score
sample = df[V_COLS].sample(n=min(20_000, len(df)), random_state=RANDOM_STATE)
ks, inertia, sil = [5, 10, 15, 20, 25, 30], [], []
for k in ks:
    km = MiniBatchKMeans(n_clusters=k, batch_size=4096, n_init=3, random_state=RANDOM_STATE).fit(sample)
    inertia.append(km.inertia_)
    sil.append(silhouette_score(sample, km.labels_, sample_size=min(5_000, len(sample)), random_state=RANDOM_STATE))
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
a1.plot(ks, inertia, marker="o", color="#444"); a1.set_title("Elbow plot"); a1.set_xlabel("k"); a1.set_ylabel("Inertia")
a2.plot(ks, sil, marker="o", color="#b3122b"); a2.set_title("Silhouette score"); a2.set_xlabel("k")
fig.tight_layout(); fig.savefig(SHOT_DIR / "w1_kmeans_elbow_silhouette.png", dpi=130); plt.show()
pd.DataFrame({"k": ks, "inertia": inertia, "silhouette": sil})
"""),
md("### Cell 7 - Stratified train/test split (BEFORE any scaling or resampling)"),
code("""
# Cell 7 - Split BEFORE any scaling or resampling
FEATURES = V_COLS + ["Amount", "Time", "Hour_Sin", "Hour_Cos"]
X = df[FEATURES]
y = df["Class"]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE)
print(f"Train: {len(X_train):,} rows | fraud rate {y_train.mean():.5f}")
print(f"Test : {len(X_test):,} rows | fraud rate {y_test.mean():.5f}")
"""),
md("### Cell 8 - Task 3: RobustScaler on Amount and Time (fit on train only)"),
code("""
# Cell 8 - RobustScaler: (x - median) / IQR, so extreme charges cannot dominate
scaler = RobustScaler()
X_train, X_test = X_train.copy(), X_test.copy()
raw_amount_train = X_train["Amount"].copy()
X_train[["Amount_Scaled", "Time_Scaled"]] = scaler.fit_transform(X_train[["Amount", "Time"]])
X_test[["Amount_Scaled", "Time_Scaled"]] = scaler.transform(X_test[["Amount", "Time"]])
X_train = X_train.drop(columns=["Amount", "Time"])
X_test = X_test.drop(columns=["Amount", "Time"])
joblib.dump(scaler, MODEL_DIR / "robust_scaler.joblib")
print("Learned medians:", scaler.center_, "| IQRs:", scaler.scale_)

# Evidence: before/after boxplot of Amount
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 4))
a1.boxplot(raw_amount_train, showfliers=True); a1.set_title("Amount (raw)")
a2.boxplot(X_train["Amount_Scaled"], showfliers=True); a2.set_title("Amount (RobustScaler)")
fig.tight_layout(); fig.savefig(SHOT_DIR / "w1_amount_before_after_robustscaler.png", dpi=130); plt.show()
X_train[["Amount_Scaled", "Time_Scaled"]].describe()
"""),
md("""
### Cell 9 - Task 4: SMOTE on the training data
`sampling_strategy=0.10` makes fraud 10% of the legitimate count. A full 1:1 balance creates far more synthetic points than real ones and usually hurts precision.
"""),
code("""
# Cell 9 - Oversample the minority class on TRAIN only
test_rows_before, test_fraud_before = len(X_test), int(y_test.sum())
smote = SMOTE(sampling_strategy=0.10, k_neighbors=5, random_state=RANDOM_STATE)
X_train_res, y_train_res = smote.fit_resample(X_train, y_train)
summary = pd.DataFrame({"before_smote": y_train.value_counts(), "after_smote": pd.Series(y_train_res).value_counts()}
                       ).rename(index={0: "legitimate", 1: "fraud"})
summary.loc["fraud_share_pct"] = summary.loc["fraud"] / summary.loc[["legitimate", "fraud"]].sum() * 100
print(summary)
# Check yourself: SMOTE never touches the test set
assert len(X_test) == test_rows_before and int(y_test.sum()) == test_fraud_before
print(f"Test set unchanged: {len(X_test):,} rows, {int(y_test.sum())} fraud rows")
summary
"""),
md("### Cell 10 - Save outputs and audit"),
code("""
# Cell 10 - Persist outputs for Notebook 02 and later weeks
X_train_res.assign(Class=np.asarray(y_train_res)).to_parquet(OUT_DIR / "train_resampled.parquet", index=False)
X_test.assign(Class=y_test.values).to_parquet(OUT_DIR / "test.parquet", index=False)
df.to_parquet(OUT_DIR / "transactions_clean.parquet", index=False)
(OUT_DIR / "data_quality_audit.json").write_text(json.dumps(audit, indent=2))
hourly.reset_index().to_csv(OUT_DIR / "hourly_profile.csv", index=False)
for f in sorted(OUT_DIR.iterdir()):
    print(f"{f.name:32s} {f.stat().st_size / 1e6:8.1f} MB")
"""),
]

# ----------------------------------------------------------------------------------------------
# NOTEBOOK 02
# ----------------------------------------------------------------------------------------------
nb2 = [
md("""
# 02 - Risk Scoring and Threshold Analysis (Week 1)
Produces a fraud probability for **every** transaction using 5-fold stratified cross-validation, so each row is scored by a model that never saw it (out-of-fold). RobustScaler and SMOTE sit **inside** the pipeline and are re-fitted on the training folds only.

**Rule 2: never report accuracy.** Lead with PR-AUC, recall, precision and false positive rate.
"""),
code("""
# 02_risk_scoring.ipynb | Cell 1 - Setup and pipeline factory
import json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import RobustScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import average_precision_score, roc_auc_score, precision_recall_curve

sys.path.append(str(Path("../src").resolve()))
try:
    from imblearn.pipeline import Pipeline
    from imblearn.over_sampling import SMOTE
except ImportError:
    from smote_lite import Pipeline, SMOTE
    print("imbalanced-learn not found - using src/smote_lite.py (same leak-free behaviour)")

RANDOM_STATE = 42
OUT_DIR = Path(os.environ.get("FRAUD_OUT_DIR", "../data/processed")); MODEL_DIR = Path("../models")
SHOT_DIR = Path("../reports/screenshots"); SHOT_DIR.mkdir(parents=True, exist_ok=True)
df = pd.read_parquet(OUT_DIR / "transactions_clean.parquet")
V_COLS = [f"V{i}" for i in range(1, 29)]
FEATURES = V_COLS + ["Amount", "Time", "Hour_Sin", "Hour_Cos"]
X, y = df[FEATURES], df["Class"]

def build_pipeline(model):
    \"\"\"Scaling and SMOTE live INSIDE the pipeline, so they are re-fitted on the training folds only.\"\"\"
    preprocess = ColumnTransformer([("robust", RobustScaler(), ["Amount", "Time"])], remainder="passthrough")
    return Pipeline([
        ("preprocess", preprocess),
        ("smote", SMOTE(sampling_strategy=0.10, random_state=RANDOM_STATE)),
        ("model", model),
    ])

candidates = {
    "logistic_regression": LogisticRegression(max_iter=2000, C=0.1),
    "hist_gradient_boosting": HistGradientBoostingClassifier(
        learning_rate=0.08, max_iter=int(os.environ.get("FRAUD_HGB_ITER", 300)), max_leaf_nodes=31,
        l2_regularization=1.0, random_state=RANDOM_STATE),
}
"""),
md("### Cell 2 - Cross-validated comparison and out-of-fold probabilities"),
code("""
# Cell 2 - 5-fold stratified CV, out-of-fold probabilities for every row
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
results, oof = [], {}
for name, model in candidates.items():
    proba = cross_val_predict(build_pipeline(model), X, y, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
    oof[name] = proba
    results.append({"model": name, "pr_auc": average_precision_score(y, proba), "roc_auc": roc_auc_score(y, proba)})
scores = pd.DataFrame(results).sort_values("pr_auc", ascending=False)
scores.to_csv(OUT_DIR / "model_comparison.csv", index=False)
scores
"""),
code("""
# Evidence: precision-recall curves for both candidate models
fig, ax = plt.subplots(figsize=(6, 4.5))
for name, proba in oof.items():
    p, r, _ = precision_recall_curve(y, proba)
    ax.plot(r, p, label=f"{name} (PR-AUC {average_precision_score(y, proba):.3f})")
ax.axhline(y.mean(), color="grey", ls="--", label=f"No-skill baseline ({y.mean():.4f})")
ax.set_xlabel("Recall"); ax.set_ylabel("Precision"); ax.set_title("Out-of-fold precision-recall curves"); ax.legend()
fig.tight_layout(); fig.savefig(SHOT_DIR / "w1_precision_recall_curves.png", dpi=130); plt.show()
"""),
md("### Cell 3 - Threshold trade-off curve"),
code("""
# Cell 3 - Pick the best model and measure every threshold from 0.00 to 1.00
best = scores.iloc[0]["model"]
print("Best model by PR-AUC:", best)
df["fraud_probability"] = np.round(oof[best], 6)
is_fraud = df["Class"] == 1
total_fraud_loss = df.loc[is_fraud, "Amount"].sum()
rows = []
for t in np.round(np.arange(0.0, 1.0001, 0.01), 2):
    flag = df["fraud_probability"] >= t
    tp = int((flag & is_fraud).sum()); fp = int((flag & ~is_fraud).sum())
    fn = int((~flag & is_fraud).sum()); tn = int((~flag & ~is_fraud).sum())
    prevented = df.loc[flag & is_fraud, "Amount"].sum()
    rows.append({
        "threshold": t, "flagged": tp + fp, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(tp / (tp + fp), 6) if (tp + fp) else None,
        "recall": round(tp / (tp + fn), 6),
        "fpr": round(fp / (fp + tn), 8),
        "prevented_loss": round(prevented, 2),
        "missed_loss": round(total_fraud_loss - prevented, 2),
    })
curve = pd.DataFrame(rows)
curve[curve["threshold"].isin([0.1, 0.3, 0.5, 0.7, 0.9])]
"""),
md("""
### Cell 4 - Segment risk profile
Tier rule: **High** if the segment fraud rate is at least 3x the overall rate, **Medium** if between 1x and 3x, **Low** if below the overall rate.
"""),
code("""
# Cell 4 - One row per Behavioural Risk Segment
overall_rate = df["Class"].mean()
df["fraud_amount"] = df["Amount"] * df["Class"]
seg = (df.groupby("Risk_Segment")
         .agg(txn_count=("txn_id", "size"), fraud_count=("Class", "sum"), total_amount=("Amount", "sum"),
              avg_amount=("Amount", "mean"), fraud_loss=("fraud_amount", "sum"),
              avg_fraud_probability=("fraud_probability", "mean"))
         .reset_index())
seg["fraud_rate"] = seg["fraud_count"] / seg["txn_count"]
seg["risk_lift"] = seg["fraud_rate"] / overall_rate
seg["risk_tier"] = pd.cut(seg["risk_lift"], bins=[-np.inf, 1, 3, np.inf], labels=["Low", "Medium", "High"], right=False)
seg.sort_values("fraud_loss", ascending=False)
"""),
md("### Cell 5 - Export for SQL, Excel and BI"),
code("""
# Cell 5 - Exports used by Weeks 2, 3 and 4
export = df.rename(columns={
    "Time": "time_seconds", "Day_Index": "day_index", "Hour_Index": "hour_index",
    "Hour_of_Day": "hour_of_day", "Amount": "amount", "Risk_Segment": "risk_segment", "Class": "is_fraud"})
export["time_seconds"] = export["time_seconds"].astype("int64")
export["risk_score"] = (export["fraud_probability"] * 100).round(2)
cols = ["txn_id", "time_seconds", "day_index", "hour_index", "hour_of_day", "amount",
        "risk_segment", "is_fraud", "fraud_probability", "risk_score"]
export[cols].to_csv(OUT_DIR / "transactions_scored.csv", index=False)
seg_out = seg.round(6).rename(columns={"Risk_Segment": "risk_segment"})
seg_out.to_csv(OUT_DIR / "segment_profile.csv", index=False)
curve.to_csv(OUT_DIR / "threshold_curve.csv", index=False)

# Final model trained on all rows, for future scoring
final_model = build_pipeline(candidates[best]).fit(X, y)
joblib.dump(final_model, MODEL_DIR / "fraud_model.joblib")

golden = {
    "transactions": int(len(export)),
    "fraud_count": int(export["is_fraud"].sum()),
    "total_fraud_loss": round(float(export.loc[export["is_fraud"] == 1, "amount"].sum()), 2),
    "best_model": best,
}
(OUT_DIR / "golden_numbers.json").write_text(json.dumps(golden, indent=2))
print("Reconciliation totals (must match SQL, Excel and BI):")
print(f" transactions     : {golden['transactions']:,}")
print(f" fraud count      : {golden['fraud_count']:,}")
print(f" total fraud loss : {golden['total_fraud_loss']:,.2f}")
"""),
md("""
**Save these three reconciliation totals** into the README. Every later week must reproduce them exactly (the "golden numbers").
"""),
code("""
# Precision / recall / FPR at the thresholds required for the Week 1 report
curve[curve["threshold"].isin([0.3, 0.5, 0.7])][["threshold", "flagged", "tp", "fp", "fn", "precision", "recall", "fpr", "prevented_loss", "missed_loss"]]
"""),
]

for name, cells in (("01_data_preparation.ipynb", nb1), ("02_risk_scoring.ipynb", nb2)):
    path = ROOT / "notebooks" / name
    path.write_text(json.dumps(notebook(cells), indent=1), encoding="utf-8")
    print("wrote", path.relative_to(ROOT))
