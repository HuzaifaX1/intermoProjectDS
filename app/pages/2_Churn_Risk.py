import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from common import setup, scores
from src.llm import explainer

client = setup("Churn Risk & Customer Drill-down", "⚠️")
s = scores()
active = s[s.churned == 0].copy()
f1, f2, f3 = st.columns(3)
band = f1.multiselect("Risk band", ["High", "Medium", "Low"], default=["High"])
country = f2.multiselect("Country", sorted(active.country.unique()))
plan = f3.multiselect("Plan", sorted(active.current_plan.unique()))
v = active[active.risk_band.isin(band)]
if country: v = v[v.country.isin(country)]
if plan: v = v[v.current_plan.isin(plan)]
v = v.assign(revenue_at_risk=(v.churn_probability * v.monthly_price).round(2)).sort_values("revenue_at_risk", ascending=False)
st.caption(f"{len(v):,} active customers match. Revenue-at-risk = churn probability × monthly price.")
cols = ["customer_id", "country", "current_plan", "segment_name", "churn_probability", "risk_band", "monthly_price", "customer_lifetime_value", "revenue_at_risk"]
st.dataframe(v[cols].head(500), use_container_width=True)
st.download_button("Download list (CSV)", v[cols].to_csv(index=False), "high_risk_customers.csv")

st.divider(); st.subheader("Why is this customer at risk? (explanation + recommended action)")
default = v.customer_id.iloc[0] if len(v) else ""
cid = st.text_input("Customer ID", default).strip().upper()
if cid and st.button("Explain & recommend"):
    rec = explainer.retention_recommendation(cid, client)
    if rec is None:
        st.error("Customer not found.")
    else:
        ex = rec["explanation"]
        m1, m2, m3 = st.columns(3)
        m1.metric("Churn probability", f"{ex['churn_probability']:.0%}"); m2.metric("Risk level", ex["risk_level"]); m3.metric("Segment", rec["facts"]["segment"])
        text, mode = explainer.narrate(ex, client)
        st.markdown(text); st.caption(f"explanation mode: {mode}")
        st.dataframe(pd.DataFrame(ex["drivers"])[["label", "customer_value", "typical_value", "effect_on_probability", "direction"]], use_container_width=True)
        st.success(rec["recommendation"]); st.caption(f"recommendation mode: {rec['mode']}")
