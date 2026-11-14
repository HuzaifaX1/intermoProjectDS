import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from common import setup, scores

setup("Customer Analytics", "📊")
s = scores()
dim = st.selectbox("Break down churn by", ["country", "acquisition_channel", "customer_segment", "current_plan", "gender", "engagement_tier", "segment_name", "auto_renew"])
g = s.groupby(dim).agg(customers=("churned", "size"), churn_rate_pct=("churned", lambda x: round(100 * x.mean(), 2)),
                       avg_engagement=("engagement_score", "mean"), avg_clv=("customer_lifetime_value", "mean")).round(1).sort_values("churn_rate_pct", ascending=False)
c1, c2 = st.columns([2, 3])
c1.dataframe(g, use_container_width=True)
c2.bar_chart(g.churn_rate_pct)

st.subheader("Engagement vs churn")
bins = pd.qcut(s.watch_last_60d.rank(method="first"), 10, labels=[f"D{i}" for i in range(1, 11)])
st.bar_chart((s.groupby(bins, observed=True).churned.mean() * 100).rename("churn rate % by watch-time decile (D1 = lowest recent viewing)"))
st.subheader("Support experience vs churn")
t = s.assign(csat_band=pd.cut(s.avg_customer_satisfaction, [0, 2, 3, 4, 5.01], labels=["≤2", "2-3", "3-4", "4-5"]))
st.bar_chart((t.groupby("csat_band", observed=True).churned.mean() * 100))
st.subheader("Payment failures vs churn")
t = s.assign(fail_band=pd.cut(s.failed_payment_rate, [-.01, 0, .1, .2, 1], labels=["none", "≤10%", "10-20%", ">20%"]))
st.bar_chart((t.groupby("fail_band", observed=True).churned.mean() * 100))
