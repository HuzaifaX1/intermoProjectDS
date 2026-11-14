"""Home / Executive Overview.  Run:  streamlit run app/dashboard.py"""
import common  # noqa: F401  (sets sys.path)
import streamlit as st
import pandas as pd
from common import setup, sql, scores

setup("Executive Overview")
k = sql("""SELECT
   (SELECT COUNT(*) FROM churn_labels WHERE churned = FALSE) AS active,
   (SELECT ROUND(100.0*AVG(CASE WHEN churned THEN 1.0 ELSE 0 END),2) FROM churn_labels) AS churn_rate,
   (SELECT ROUND(SUM(u.monthly_price),2) FROM (SELECT customer_id, monthly_price, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY subscription_start_date DESC) rn FROM subscriptions) u
        JOIN churn_labels l ON l.customer_id=u.customer_id AND l.churned = FALSE WHERE u.rn=1) AS mrr,
   (SELECT ROUND(AVG(customer_satisfaction_score),2) FROM support_tickets) AS csat""").iloc[0]
s = scores()
active = s[s.churned == 0]
hi = active[active.risk_band == "High"]
c = st.columns(5)
c[0].metric("Active customers", f"{int(k.active):,}")
c[1].metric("Overall churn rate", f"{k.churn_rate}%")
c[2].metric("Monthly recurring revenue", f"${k.mrr:,.0f}")
c[3].metric("Avg support CSAT", f"{k.csat}")
c[4].metric("High-risk active customers", f"{len(hi):,}", help="Model-flagged (calibrated probability ≥ decision threshold)")

left, right = st.columns(2)
with left:
    st.subheader("Monthly revenue (successful payments)")
    rev = sql("SELECT strftime('%Y-%m', payment_date) AS month, SUM(amount) AS revenue FROM payments WHERE payment_status='Success' AND payment_date >= '2024-06-01' GROUP BY 1 ORDER BY 1") \
        if common.db.IS_SQLITE else sql("SELECT TO_CHAR(payment_date,'YYYY-MM') AS month, SUM(amount) AS revenue FROM payments WHERE payment_status='Success' AND payment_date >= DATE '2024-06-01' GROUP BY 1 ORDER BY 1")
    st.line_chart(rev.set_index("month"))
with right:
    st.subheader("Churn by country (top 10)")
    cc = s.groupby("country").agg(customers=("churned", "size"), churn_rate=("churned", "mean")).query("customers >= 100")
    st.bar_chart((cc.churn_rate * 100).sort_values(ascending=False).head(10))

a, b = st.columns(2)
with a:
    st.subheader("Churn rate by segment")
    st.bar_chart((s.groupby("segment_name").churned.mean() * 100).sort_values(ascending=False))
with b:
    st.subheader("High-risk revenue exposure by plan")
    st.bar_chart(hi.groupby("current_plan").monthly_price.sum())
st.caption("All figures are computed from the cleaned database; risk bands come from the calibrated churn model (out-of-fold scores).")
