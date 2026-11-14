import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st
from common import setup
from src.llm import reports, rca

client = setup("Reports & Root-Cause Analysis", "📝")
t1, t2 = st.tabs(["Automated business report", "Root-cause analysis agent"])
with t1:
    kind = st.radio("Period", ["weekly", "monthly", "quarterly"], index=1, horizontal=True)
    if st.button("Generate report"):
        r = reports.generate_report(kind, client)
        st.markdown(r["markdown"]); st.download_button("Download (.md)", r["markdown"], f"{kind}_report.md")
with t2:
    c1, c2 = st.columns(2)
    country = c1.selectbox("Region / country", rca.countries(), index=rca.countries().index("India") if "India" in rca.countries() else 0)
    month = c2.text_input("Month (YYYY-MM)", reports.anchor_date().strftime("%Y-%m"))
    if st.button("Investigate"):
        r = rca.investigate(country, month, client)
        st.subheader("Findings"); st.markdown(r["explanation"]); st.caption(f"mode: {r['mode']}")
        st.json(r["facts"])
        with st.expander("Investigation steps (SQL)"):
            for s in r["steps"]: st.markdown(f"**{s['step']}** ({s['rows']} rows)"); st.code(s["sql"], language="sql")
