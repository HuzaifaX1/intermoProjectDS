import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from common import setup, metrics
from src.utils.config import PROCESSED, REPORTS

setup("Model Performance & Governance", "🧪")
m = metrics("churn_metrics.json"); F = REPORTS / "figures"
c = st.columns(6)
for col, (k, lab) in zip(c, [("roc_auc", "ROC-AUC"), ("pr_auc", "PR-AUC"), ("precision", "Precision"), ("recall", "Recall"), ("f1", "F1"), ("top_decile_lift", "Top-decile lift")]):
    col.metric(lab, f"{m[k]:.2f}" + ("x" if k == "top_decile_lift" else ""))
st.caption(f"Final model: **{m['final_model']}** (calibrated). Operating threshold {m['threshold']:.2f}, chosen on out-of-fold train predictions under a retention-capacity limit; test set used once.")
st.info("ROC-AUC ≈ 0.65 is modest by design: the label is noisy and behaviour only partly explains it. The value is in *ranking* - the top-decile lift shows how much better than random targeting the model is.")
st.dataframe(pd.read_csv(PROCESSED / "churn_model_comparison.csv", index_col=0), use_container_width=True)
a, b, d = st.columns(3)
a.image(str(F / "churn_roc.png")); b.image(str(F / "churn_pr.png")); d.image(str(F / "churn_confusion.png"))
a, b = st.columns(2)
a.image(str(F / "churn_importance.png")); b.image(str(F / "churn_threshold.png"))
st.image(str(F / "churn_calibration.png"), width=380)
st.subheader("Business assumptions behind the threshold")
st.json(m["business_assumptions"])
st.subheader("Copilot safety log (last 20 queries)")
log = Path(__file__).resolve().parents[2] / "logs" / "copilot_query_log.jsonl"
if log.exists():
    st.dataframe(pd.read_json(log, lines=True).tail(20)[["ts", "source", "question", "status", "rows"]], use_container_width=True)
else:
    st.caption("No queries logged yet.")
