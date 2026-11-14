import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from common import setup
from src.llm import orchestrator as orch, text_to_sql, explainer, reports, rca
from src.llm.rag import Retriever, answer as rag_answer

client = setup("AI Analytics Copilot", "🤖")
st.caption("Ask about the data in plain English. Routes to: Text-to-SQL · support/feedback RAG · churn explanation · retention advice · reports · root-cause analysis.")


@st.cache_resource(show_spinner="Indexing support tickets & feedback...")
def retriever():
    return Retriever()


examples = ["What is the churn rate by country?", "Total revenue by plan", "How many high risk customers by segment?",
            "What are customers complaining about regarding buffering?", "Why is CUST004701 at risk?", "What should we do to retain CUST004701?",
            "Why did churn change in India?", "Generate a monthly report"]
ex = st.selectbox("Try an example", [""] + examples)
q = st.chat_input("Ask a question...") or (ex if ex else None)
if "history" not in st.session_state: st.session_state.history = []
for h in st.session_state.history:
    with st.chat_message(h["role"]): st.markdown(h["content"])

if q:
    with st.chat_message("user"): st.markdown(q)
    st.session_state.history.append({"role": "user", "content": q})
    intent = orch.route(q, client)
    with st.chat_message("assistant"):
        st.caption(f"intent → `{intent}` · {client.label}")
        out = ""
        import re
        if intent == "sql":
            r = text_to_sql.ask(q, client)
            out = r["answer"]; st.markdown(out)
            if r["sql"]: 
                with st.expander("Generated SQL (validated, read-only)"): st.code(r["sql"], language="sql")
            if not r["df"].empty:
                st.dataframe(r["df"], use_container_width=True)
                d = r["df"]; nums = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c])]
                if 2 <= len(d) <= 40 and len(d.columns) == 2 and len(nums) == 1:      # simple category + metric -> chart
                    st.bar_chart(d.set_index(d.columns[0])[nums[0]])
            if r["status"] != "ok": st.warning(f"status: {r['status']}")
        elif intent in ("customer_explain", "retention"):
            m = orch.CUST.search(q)
            if not m: out = "Please include a customer ID like CUST004701."; st.markdown(out)
            else:
                cid = m.group(0).upper()
                rec = explainer.retention_recommendation(cid, client)
                if rec is None: out = f"Customer {cid} not found."; st.markdown(out)
                else:
                    t, _ = explainer.narrate(rec["explanation"], client); out = t + ("\n\n" + rec["recommendation"] if intent == "retention" else "")
                    st.markdown(out); st.dataframe(pd.DataFrame(rec["explanation"]["drivers"]), use_container_width=True)
        elif intent == "report":
            rep = reports.generate_report(orch.detect_period(q), client); out = rep["markdown"]; st.markdown(out)
            st.download_button("Download report (.md)", out, "business_report.md")
        elif intent == "rca":
            country = orch.detect_country(q, rca.countries())
            if not country: out = "Which country should I investigate? (e.g. 'Why did churn change in India?')"; st.markdown(out)
            else:
                r = rca.investigate(country, client=client); out = r["explanation"]; st.markdown(f"**Root-cause analysis: {country}, {r['facts']['month']}**\n\n{out}")
                with st.expander("Evidence & SQL steps"):
                    st.json(r["facts"])
                    for s_ in r["steps"]: st.markdown(f"**{s_['step']}**"); st.code(s_["sql"], language="sql")
        else:
            r = rag_answer(q, retriever(), client); out = r["answer"]; st.markdown(out)
            if r["n_records"]:
                with st.expander(f"Source records ({r['n_records']})"): st.dataframe(r["records"][["doc_id", "source", "category", "rating", "text"]], use_container_width=True)
    st.session_state.history.append({"role": "assistant", "content": out})
