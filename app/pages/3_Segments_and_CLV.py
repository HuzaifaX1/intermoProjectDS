import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from common import setup, scores, metrics
from src.utils.config import PROCESSED, REPORTS

setup("Segments & Lifetime Value", "🧩")
prof = pd.read_csv(PROCESSED / "segment_profiles.csv")
st.subheader("Customer segments (K-Means)")
st.dataframe(prof, use_container_width=True)
st.image(str(REPORTS / "figures" / "seg_heatmap.png"), caption="Centroid profile (z-scores) used to name the segments")
m = metrics("segmentation_metrics.json")
st.caption(f"K = {m['K']}. Silhouette is modest (~0.12) and almost flat across K: behaviour is a continuum, so segments are practical groupings, not natural islands.")

st.subheader("Customer lifetime value")
clv = pd.read_csv(PROCESSED / "clv_model_comparison.csv", index_col=0)
st.dataframe(clv, use_container_width=True)
cm = metrics("clv_metrics.json")
st.markdown(f"Best model: **{cm['best_model']}**. Note the naive *tenure × price* baseline is already strong - CLV is largely mechanical (tenure × plan price), "
            "so the model's value is the small lift plus the behavioural drivers below.")
c1, c2 = st.columns(2)
c1.image(str(REPORTS / "figures" / "clv_actual_vs_pred.png")); c2.image(str(REPORTS / "figures" / "clv_importance.png"))
s = scores()
st.subheader("Value × risk matrix (active customers)")
a = s[s.churned == 0].assign(value_tier=lambda d: pd.qcut(d.customer_lifetime_value.rank(method="first"), 4, labels=["Q4 low", "Q3", "Q2", "Q1 high"]))
st.dataframe(pd.crosstab(a.value_tier, a.risk_band), use_container_width=True)
