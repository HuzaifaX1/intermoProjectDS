import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from common import setup, sql
from src.llm.rag import Retriever, answer as rag_answer
from database import sql_builder as sb
from src.database import db

client = setup("Support Intelligence", "🎧")


@st.cache_resource(show_spinner="Indexing tickets & feedback...")
def retriever():
    return Retriever()


D = "sqlite" if db.IS_SQLITE else "pg"
t1, t2, t3 = st.tabs(["Complaint search & AI summary", "Sentiment view", "Trends"])
with t1:
    q = st.text_input("Search tickets & feedback", "payment failures and double charges")
    src = st.radio("Source", ["both", "ticket", "feedback"], horizontal=True)
    if st.button("Search & summarise") and q:
        r = rag_answer(q, retriever(), client, source=None if src == "both" else src)
        st.markdown(r["answer"]); st.caption(f"Based on {r['n_records']} retrieved records · mode: {r['mode']}")
        if r["n_records"]:
            st.dataframe(r["records"][["doc_id", "source", "category", "rating", "text", "score"]], use_container_width=True)
with t2:
    fb = sql("SELECT sentiment_validated AS sentiment, rating, COUNT(*) AS n FROM customer_feedback GROUP BY 1, 2")
    st.subheader("Review sentiment (validated against star ratings)")
    st.bar_chart(fb.pivot_table(index="rating", columns="sentiment", values="n", aggfunc="sum").fillna(0))
    mis = sql("SELECT SUM(sentiment_mismatch) AS wrong, COUNT(*) AS total FROM customer_feedback").iloc[0]
    st.caption(f"{int(mis.wrong)} of {int(mis.total)} raw sentiment labels ({100 * mis.wrong / mis.total:.1f}%) disagreed with the rating and were corrected.")
    cat = sql("SELECT issue_category AS category, COUNT(*) AS tickets, ROUND(AVG(customer_satisfaction_score),2) AS avg_csat, ROUND(AVG(resolution_time_hours),1) AS avg_resolution_h FROM support_tickets GROUP BY 1 ORDER BY 2 DESC")
    st.subheader("Complaint categories"); st.dataframe(cat, use_container_width=True)
with t3:
    tr = sql(sb.render("SELECT @YM(ticket_date) AS month, COUNT(*) AS tickets, AVG(customer_satisfaction_score) AS avg_csat, AVG(resolution_time_hours) AS avg_resolution_h "
                       "FROM support_tickets WHERE ticket_date IS NOT NULL GROUP BY @YM(ticket_date) ORDER BY 1", D)).set_index("month").tail(18)
    c1, c2 = st.columns(2); c1.subheader("Tickets per month"); c1.line_chart(tr.tickets); c2.subheader("Avg resolution hours"); c2.line_chart(tr.avg_resolution_h)
    sub = sql(sb.render("SELECT @YM(ticket_date) AS month, issue_subcategory, COUNT(*) AS n FROM support_tickets WHERE ticket_date IS NOT NULL GROUP BY 1, 2", D))
    last = sorted(sub.month.unique())[-3:]
    top = sub[sub.month.isin(last)].groupby("issue_subcategory").n.sum().sort_values(ascending=False).head(8)
    st.subheader(f"Top complaint sub-categories, last 3 months ({last[0]} → {last[-1]})"); st.bar_chart(top)
