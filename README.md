# Netflix Customer Intelligence & AI Analytics Copilot

End-to-end data-science / analytics-engineering project modelled on a subscription streaming business:
**SQL analytics → data engineering → ML (churn, segmentation, CLV) → Generative-AI copilot → Streamlit app.**

| | |
|---|---|
| Data | 8,000 customers · 8,875 subscription segments · 66,422 viewing sessions · 110,735 payments · 6,120 tickets · 5,046 reviews · 500 titles |
| Snapshot ("today") | 2026-06-30 |
| Stack | Python, pandas, scikit-learn, SQL (PostgreSQL schema; SQLite for zero-setup), Streamlit, LLM via plain HTTPS (Anthropic / OpenAI / Ollama) |

## Quick start
```bash
pip install -r requirements.txt
python run_pipeline.py                 # clean -> DB -> features -> 3 models -> SQL checks -> tests -> notebooks  (~10 min on 1 CPU)
streamlit run app/dashboard.py     # the app
```
Everything needed is already in the repo, so you can also just run the app (the DB is rebuilt in seconds by `python -m database.load_data && python -m database.load_ml_outputs`).
Optional: `cp .env.example .env` and set `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`) for free-form copilot questions. **No key → offline template mode**, clearly labelled in the sidebar.

## What is in the repo
```
data/raw/                 original CSVs (9 tables)          data/processed/  cleaned tables, features, scores, profiles
database/                 schema.sql (PostgreSQL) · load_data.py · sql_builder.py -> sql_business_questions.sql (37 queries)
src/data_processing/      cleaning.py (auditable, writes reports/data_quality_report.json)
src/features/             build_features.py (58 columns, leak-free, as-of snapshot)
src/models/               churn.py · segmentation.py · clv.py
src/llm/                  text_to_sql · sql_guard · rag · explainer(+retention) · reports · rca · orchestrator · grounding · llm_client
app/                      Streamlit: dashboard.py (executive) + 7 pages: Customer Analytics, Churn Risk, Segments & CLV, AI Copilot, Support Intelligence, Reports & RCA, Model Performance
notebooks/                8 executed notebooks (cleaning, EDA [28 charts], features, churn, segmentation, CLV, SQL, copilot demo)
tests/                    15 tests (+ Streamlit smoke test, 37-query runner)      docs/   ARCHITECTURE, MODEL_CARD, DATA_CAVEATS, PROJECT_REPORT, RESUME_AND_INTERVIEW
```

## Results (all reproducible from the repo)
**Churn model** (calibrated HistGradientBoosting; 80/20 stratified split, 5-fold CV for selection, threshold chosen on out-of-fold train predictions, test set used once)

| ROC-AUC | PR-AUC | Precision | Recall | F1 | Top-decile lift | Brier |
|---:|---:|---:|---:|---:|---:|---:|
| 0.65 | 0.37 | 0.36 | 0.50 | 0.42 | 1.78× (44% vs 25% base) | 0.177 |

ROC-AUC ≈ 0.65 is modest. Logistic regression (CV AUC 0.662 ± 0.020), random forest (0.661) and boosting (0.658) are statistically tied → the label is noisy and only partly explained by behaviour. The value is **ranking + a business threshold** (0.29: flags ~33% of customers, capacity-constrained, maximising expected retention value), not accuracy. Top drivers (permutation importance): tenure, failed-payment rate, support CSAT, recent watch time.

**Segmentation:** 7 K-Means segments, churn from 43% (Billing-Friction) to 17% (Engaged New Joiners). Silhouette ≈ 0.12 (flat across K) – segments are practical groupings of a continuum.
**CLV:** HistGB R² 0.979 / MAE $9.80 vs naive tenure×price R² 0.958 / MAE $12.38 – CLV is mostly mechanical; the model adds a small lift.

## The 6 copilot capabilities
1. **Text-to-SQL** – LLM (or offline templates) → *validator* (SELECT-only, blocked verbs, table/column check) → **read-only connection**, row cap, timeout → plain-language answer; every query logged.
2. **RAG** over tickets + feedback (TF-IDF retrieval by default; ChromaDB optional) with source records shown.
3. **Churn explanation** – per-customer drivers via single-feature ablation; LLM only narrates computed facts.
4. **Automated reports** (weekly/monthly/quarterly) – *Calculated facts* and *AI interpretation* are separate sections.
5. **Root-cause analysis** – fixed 6-step SQL investigation; says "no increase" when there is none; small-sample warning.
6. **Retention recommendation** – rule-based play (value × risk × billing/support signals); LLM only rewrites it.
**Anti-hallucination:** every LLM narrative is rejected (→ deterministic template) if it contains a number not present in the computed facts.

## Honest limitations / what was and was not verified here
* **Executed and tested here:** cleaning, SQLite DB, all 37 queries (SQLite), 3 models, all 6 copilot capabilities in offline mode, 15 tests, 8 notebooks, 28 EDA figures.
* **Not executed here (no network/Postgres/Streamlit in the build sandbox):** the PostgreSQL rendering of the 37 queries (`database/sql_business_questions.sql`, generated from the same source and dialect-translated), real LLM calls (code path tested with mocked HTTP only), ChromaDB backend, and the live Streamlit UI (every page was run against a stub `streamlit`; run it once yourself). Do a quick pass of these before presenting them as verified.
* The dataset is synthetic: viewing/payments continue after `churn_date`, viewing volume doubles in May–Jun 2026, plan-change rows carry the new plan's price. See `docs/DATA_CAVEATS.md` for how each was handled.
