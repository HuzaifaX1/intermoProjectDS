# Architecture

```
 9 raw CSVs ──► cleaning.py ──► data/processed/*.csv ──► database (PostgreSQL schema / SQLite)
 (data/raw)     (auditable,                                    │  schema.sql: PKs, FKs, 17 indexes
                 data_quality_report.json)                     │  load_data.py  → 9 tables
                                                               │  load_ml_outputs.py → ml_churn_scores, ml_customer_segments, ml_clv_predictions
                                                               ▼
        build_features.py ──► customer_features.csv (8,000 × 58, as-of 2026-06-30, leak-free)
                                   │
              ┌────────────────────┼──────────────────────┐
              ▼                    ▼                      ▼
         churn.py             segmentation.py           clv.py        (models/*.joblib, reports/*.json, figures)
   calibrated HistGB           K-Means (K=7)        HistGB regressor
              └────────────────────┬──────────────────────┘
                                   ▼
 ┌───────────────────────── AI COPILOT (src/llm) ─────────────────────────┐
 │ orchestrator.route()  → LLM classifier  | regex fallback                │
 │  text_to_sql ─► sql_guard ─► read-only DB (row cap, timeout, log)       │
 │  rag (TF-IDF | Chroma) over tickets + feedback                          │
 │  explainer (ablation drivers) ─► retention rules ─► LLM rewrite         │
 │  reports (SQL facts | AI interpretation)   rca (6-step SQL plan)        │
 │  grounding.py: reject any narrative containing numbers not in the facts │
 │  llm_client: Anthropic | OpenAI | Ollama over HTTPS | offline templates │
 └─────────────────────────────────────────────────────────────────────────┘
                                   ▼
        Streamlit: dashboard + 7 pages (Customer Analytics, Churn Risk, Segments & CLV,
                   AI Copilot, Support Intelligence, Reports & RCA, Model Performance)
```

## Design decisions worth defending
* **Read-only by construction.** The validator is the first line of defence; the SQLite connection is opened `mode=ro` (PostgreSQL: `default_transaction_read_only=on`) so a validator bug still cannot write.
* **LLM narrates, code computes.** All numbers come from SQL / the model; the LLM only turns them into prose and is rejected if it adds a number.
* **Offline mode is a feature, not a stub.** With no API key every capability degrades to deterministic templates, so the app is always demoable and testable.
* **One SQL source, two dialects.** `database/sql_builder.py` renders the 37 queries to PostgreSQL (deliverable) and SQLite (executed in tests) from one definition.
* **As-of-snapshot features.** Avoids label leakage; scores for training rows are out-of-fold.
