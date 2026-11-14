# Netflix Customer Intelligence & AI Analytics Copilot - Project Report

## 1. Problem and approach
A subscription streaming business needs to know **who will churn, why, and which customers are worth a retention offer**, and managers need to ask these questions in plain English. I built a platform on the nine provided tables (8,000 customers, 66k viewing sessions, 111k payments, 6k tickets, 5k reviews): relational database → 37 SQL analyses → cleaning/feature pipeline → three ML models → a six-capability AI copilot → Streamlit app.

## 2. Data engineering
* **Cleaning (12 documented issues, fully auditable in `reports/data_quality_report.json`)**: 48 duplicate customers removed; 83 country spellings → 20 countries (409 missing imputed from login location); age fixed (342 missing, 21 impossible); device standardised; 161 watch-time outliers winsorised; 1,112 anomalous payment amounts handled (906 restored to expected price); payments linked to subscriptions by date window (100%); 61 malformed ticket dates nulled rather than invented; 5.2% mislabelled review sentiments corrected from star ratings.
* **Data-integrity findings** a naive pipeline would miss: old rows of plan changes carry the *new* plan's price (570 rows); behaviour continues after `churn_date`; viewing volume doubles in May-Jun 2026. Each drove a design decision (see `docs/DATA_CAVEATS.md`).
* **Database:** PostgreSQL schema (9 tables, PKs/FKs, 17 indexes) + SQLite build; loads with zero FK violations.

## 3. SQL analytics (37 questions, 15 / 12 / 10 by tier)
All run (SQLite); PostgreSQL rendering generated from the same source. Highlights: overall churn **24.9%** (1,991 / 8,000); MRR by plan - Standard $35.3k, Premium $28.8k, Basic $17.3k; top-spend quartile = **43%** of lifetime revenue; highest-churn countries South Korea 29.3%, Germany 27.9%, Indonesia 26.9%; acquisition channels differ little (23.6-25.9%); top churn reasons "Too expensive" (365) and "Found alternative platform" (284); billing and streaming-quality are the biggest ticket categories and have the lowest CSAT (2.98 and 3.04).

## 4. Findings from EDA (28 charts)
Churn rises monotonically with (a) falling recent viewing (33% in the lowest decile of last-60-day watch time vs 12% in the highest), (b) payment failures (20% → 49%), (c) low support CSAT (33% at ≤ 2 vs 17% at 4-5) and ticket volume, (d) short tenure. Country, channel and plan effects are small.

## 5. Machine learning
| Model | Result |
|---|---|
| Churn (calibrated HistGB) | ROC-AUC 0.65, PR-AUC 0.37, recall 0.50 @ precision 0.36, top-decile lift 1.78× |
| Segmentation (K-Means, K=7) | segments from 43% to 17% churn; names: Billing-Friction, Disengaged At-Risk, Fading Viewers, Budget Basic, Premium Casual, Support-Satisfied Core, Engaged New Joiners |
| CLV (HistGB) | R² 0.979, MAE $9.80 (naive baseline R² 0.958, MAE $12.38) |

Evaluation integrity: stratified split, CV only on train, threshold from out-of-fold predictions, test set touched once, leakage policy enforced and unit-tested, honest out-of-fold scores for all customers. ROC-AUC ≈ 0.65 is reported as-is: the label is deliberately noisy and three model families tie; the business value is ranking (lift) and the value-aware threshold. At threshold 0.29, 1,671 active customers are high-risk, ≈ **$21.7k/month** of recurring revenue.

## 6. AI Analytics Copilot
1. Text-to-SQL with SELECT-only validation, schema checks, read-only connection, row cap, timeout, audit log.  2. RAG over tickets + feedback with record counts.  3. Per-customer churn explanation (ablation drivers).  4. Weekly/monthly/quarterly report with facts separated from interpretation.  5. Root-cause agent (6 logged SQL steps; reports "no increase" when true).  6. Retention recommendation (value × risk × billing/support rules).
Anti-hallucination: any narrative containing a number not present in the computed facts is rejected and replaced by a deterministic template. Without an API key everything runs in offline template mode.

## 7. Testing
15 automated tests (data invariants, leakage, validator attack cases, read-only enforcement, row cap, grounding, routing, fallback, mocked-LLM path), a 37-query runner, and a stub-based smoke test of every Streamlit page and copilot intent.

## 8. Limitations and next steps
Not verified in the build environment: PostgreSQL execution, live LLM calls, ChromaDB, live Streamlit rendering (code paths exercised via mocks/stubs). Modest churn AUC; illustrative economics; K-Means structure is weak. Next: SHAP explanations, XGBoost, drift monitoring, conversation memory, Docker/FastAPI, role-based views, satisfaction-prediction (optional Model 4).
