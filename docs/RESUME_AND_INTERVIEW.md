# Resume & Interview Kit - Netflix Customer Intelligence & AI Analytics Copilot

> **Before you use any claim below:** run the project yourself once (`python run_pipeline.py`, then `streamlit run app/dashboard.py`) and, if you can, (a) load the schema into a real PostgreSQL and run `database/sql_business_questions.sql`, (b) set an LLM key and try the copilot. Those three things were not executed in the environment where the project was built (see README → limitations). Only claim what you have seen working.

---
## 1. Resume

### Project title line
**Netflix Customer Intelligence & AI Analytics Copilot** | Python, SQL (PostgreSQL), scikit-learn, Streamlit, LLM APIs | *Individual project*

### Bullets (pick 4-5; each number is reproducible from the repo)
* Built an end-to-end customer-analytics platform on a 9-table subscription dataset (8,000 customers, 66K viewing sessions, 111K payments): designed a normalised PostgreSQL schema (PKs/FKs, 17 indexes) and answered **37 business questions** in SQL (CTEs, window functions, cohort retention, composite health score).
* Engineered an auditable cleaning pipeline resolving **12 data-quality issues** (duplicates, 83 country spellings, outliers, 1,112 anomalous payment amounts, malformed dates) and linked 110K payments to subscriptions by date window; found and documented a plan-price inconsistency affecting 570 subscription rows.
* Created a leak-free, as-of-snapshot feature table (58 columns, incl. 60-day engagement windows, payment-failure and support-experience signals) and trained a **calibrated gradient-boosting churn model** (ROC-AUC 0.65, **1.78× top-decile lift**); chose the operating threshold by expected retention value under a team-capacity constraint using out-of-fold predictions.
* Segmented customers with K-Means into **7 business-named segments** (churn 17-43%) and built a CLV regression that cut MAE **21%** vs a tenure×price baseline.
* Built a **6-capability AI analytics copilot** (text-to-SQL, RAG over tickets/feedback, churn explainer, automated reports, root-cause agent, retention recommender) with a **SELECT-only SQL validator, read-only connection, row cap/timeout and audit log**, plus a grounding check that rejects LLM output containing numbers not in the computed facts.
* Shipped an 8-page Streamlit app, 8 executed notebooks and 15 automated tests; flagged ≈ **$21.7K/month** of recurring revenue as high churn risk.

### One-line version (for a tight resume)
*Built an end-to-end churn-intelligence platform (PostgreSQL, 37 SQL analyses, calibrated churn model with 1.78× lift, K-Means segments, CLV model) with a guarded text-to-SQL/RAG AI copilot and Streamlit app.*

### Skills line it supports
Python · pandas · scikit-learn · SQL (window functions, CTEs, cohort analysis) · PostgreSQL · feature engineering · model calibration & threshold selection · K-Means · regression · RAG · LLM tool design & guardrails · Streamlit · testing

---
## 2. Pitch

### 30-second
"I built a customer-intelligence platform for a Netflix-style subscription business. It cleans nine relational tables, stores them in PostgreSQL, answers 37 business questions in SQL, predicts churn, segments customers and estimates lifetime value, and sits behind a Streamlit app with an AI copilot - a manager can ask in plain English and get a SQL-backed, validated answer. The parts I'm proudest of are the evaluation discipline - no leakage, honest out-of-fold scores, a threshold tied to retention economics - and the copilot's safety design."

### 2-minute
1. **Problem:** churn is the top risk; data is scattered; managers can't query it.
2. **Data:** dirty on purpose - duplicates, inconsistent countries/devices, outliers, blank foreign keys. I cleaned with documented rules and found deeper integrity issues (plan-change rows carrying the new price; behaviour continuing after churn dates).
3. **Analytics/ML:** features computed as of a snapshot date to avoid leakage; compared logistic regression, random forest, boosting; they tied at ROC-AUC ≈ 0.66, so I treat it as a ranking problem - top decile churns 44% vs 25% base - calibrated the probabilities and chose the threshold by expected value under a capacity limit.
4. **Copilot:** six capabilities wired to the same database and models; the LLM never computes numbers, and a grounding check rejects any narrative with an unsupported number. SQL is validated and executed on a read-only connection.
5. **Result:** a working app, 15 tests, and a business output: ≈ $21.7K/month recurring revenue flagged high-risk with recommended actions by value × risk.

---
## 3. Interview Q&A

### A. Data & SQL
**Q1. What data problems did you find and how did you decide what to do?**
Duplicates (48) - dropped after checking the ID was unique; inconsistent categories (83 country spellings) - explicit mapping that *raises* on anything unmapped so nothing is silently lost; missing country - imputed from the customer's most common login location, which is better than a global mode; age - impossible values nulled then median by segment plus a missing-flag; outliers - winsorised with a Q3+3·IQR rule and flagged; malformed ticket dates - set to NULL, not invented; payments - 906 inflated/zero amounts restored to the subscription's price, prorated ones kept but flagged. Every decision is counted in `data_quality_report.json`.

**Q2. How did you link payments to subscriptions?** The column was blank. I joined each payment to the customer's subscription segment whose start/end window contains the payment date (open-ended for active ones), preferring the newer segment on boundary days, with a nearest-segment fallback. 100% matched via the window; fallback never needed.

**Q3. Any surprises in the data?** Yes: (1) for plan changes the *old* row carries the *new* plan's price (570 rows; payments follow the price, not `plan_id`) so I derive plan from price actually charged; (2) viewing and payments continue after `churn_date`; (3) viewing roughly doubles in May-Jun 2026. I documented each and designed around it - e.g. I never truncate features at `churn_date`.

**Q4. Walk me through a hard SQL query.** Q20 cohort retention: bucket customers by registration month, mark each as retained at +1/+3/+6 months if they haven't churned by registration + N months, and only count cohorts old enough to be observable at that horizon - otherwise recent cohorts look artificially good. Or Q37 health score: normalised components (recency, failure rate, CSAT, tenure, plan) with explicit weights, risk = 100 − health.

**Q5. Why a window function instead of a self-join?** `ROW_NUMBER() OVER (PARTITION BY customer ORDER BY start DESC)` gets "latest row per customer" in one pass, is easier to read and avoids duplicate rows from ties in a join on MAX(date).

**Q6. Did you test the PostgreSQL SQL?** *(be honest)* I wrote the queries once with a small dialect layer, executed them on SQLite, and generated the PostgreSQL file from the same source; then I ran it on PostgreSQL myself. *(Only say the last part if you did.)*

### B. Modelling
**Q7. Your AUC is only 0.65. Is that bad?** The label is deliberately noisy: logistic regression, random forest and boosting all land at ≈ 0.66 in CV, so extra model complexity doesn't help - the ceiling is the data. What matters is ranking and decisions: the top-scored decile churns at 44% versus a 25% base rate (1.78× lift) and recall is 50% at 36% precision. I'd report it honestly rather than chase a leaky 0.9.

**Q8. How did you prevent leakage?** Features come from behaviour up to a snapshot date; `churned`, `churn_date`, `churn_reason`, `subscription_status`, `cancellation_*` are never used; CLV is excluded from the churn model; CLV model excludes payment-derived columns; selection by CV on train only; threshold from out-of-fold predictions; test set used once; there's a unit test asserting banned columns aren't features.

**Q9. Why not truncate features at the churn date?** In this data churned customers keep viewing after `churn_date`; truncating would give churners shorter windows than active customers, so window *length* would leak the label.

**Q10. How did you handle class imbalance?** It's mild (25%). I used class-weighting during model comparison, then calibrated the final model (sigmoid) so probabilities are meaningful, and handled the trade-off through the threshold rather than resampling.

**Q11. Why calibrate?** Class weights distort probabilities. The threshold economics and the copilot's "70% risk" statements need real probabilities; Brier score 0.177 and the calibration curve are reported.

**Q12. How did you choose the threshold?** Expected value = true positives × save-rate × (6 months × avg price) − offers sent × cost, maximised on out-of-fold train predictions subject to contacting ≤ 35% of customers (team capacity). Unconstrained it would flag 76% of customers (threshold 0.18) - mathematically optimal but operationally silly. The assumptions ($4 offer, 30% save rate) are illustrative and editable.

**Q13. Precision vs recall - which matters?** Depends on cost asymmetry: a wasted $4 offer is cheap relative to losing ~$80 of revenue, so recall-leaning thresholds are justified, but capacity bounds it.

**Q14. Why gradient boosting if logistic regression is as good?** They're statistically tied; boosting captures non-linear thresholds (e.g. failure rate > 20%) and had lower fold variance. Logistic regression is a legitimate simpler choice and swapping is one line. I'd say that plainly.

**Q15. What are the main churn drivers?** By permutation importance: tenure, failed-payment rate, support CSAT, recent (60/90-day) watch time, ticket count. EDA agrees: churn 33% → 12% from lowest to highest recent-watch decile; 20% → 49% across failure-rate bands.

**Q16. Why K-Means and how did you choose K?** Required by the brief and interpretable. Elbow is smooth and silhouette is low and flat (≈ 0.12) - the data has no crisp clusters. I picked K = 7 as the largest K in 4-7 within 0.01 of the best silhouette, for actionability, and said so. I validated the segments by churn and value: 43% → 17% churn.

**Q17. CLV R² is 0.98 - impressive?** Not really: CLV is mostly tenure × price and a naive baseline gets 0.958. I excluded payment-derived inputs so the model isn't an identity, and report a 21% MAE improvement over the baseline. I'd use CLV as a value tier, not a forecast.

**Q18. How would you deploy/monitor it?** Batch score weekly; log score distribution and feature drift (PSI); track lift on realised churn; retrain on drift or quarterly; A/B test the retention offers (a model identifies *who*, not whether the offer *works*).

### C. GenAI / Copilot
**Q19. How is your text-to-SQL safe?** Four layers: (1) validator - single SELECT/WITH only, blocked verbs, string-literal masking, table and column checks against the real schema; (2) read-only connection (SQLite `mode=ro`, Postgres read-only transaction), so a validator bug still can't write; (3) row cap and timeout; (4) audit log of every question/SQL/status. One automatic repair attempt on errors. Attack cases (DROP, stacked statements, CTE-wrapped DELETE, comment tricks) are in the tests.

**Q20. How do you stop the LLM hallucinating numbers?** The LLM never computes; SQL and the model do. Narratives get only computed facts, and a grounding check extracts every number from the text and rejects it if it isn't in the facts (with tolerance for rounding/percent forms); then a deterministic template is used. It's tested with a mocked LLM that tries to inject a fake number.

**Q21. What if there is no LLM key / the API is down?** Offline mode: template-based SQL (37 tested queries + a metric-by-dimension grammar), extractive RAG summaries and templated narratives - all still pass the same validator. The UI labels the mode.

**Q22. How does RAG work here?** Tickets and feedback are indexed (TF-IDF with bigrams by default; ChromaDB optional); the top-k records are retrieved, the LLM summarises only those and must state how many records it used; source rows are shown in the UI. *(Be upfront that the default retriever is lexical, not neural embeddings; swapping in embeddings is a one-class change.)*

**Q23. How is the churn explanation computed?** Model-agnostic single-feature ablation: replace each feature with the population median and measure the drop in predicted probability; the top changes are the drivers. SHAP is the obvious upgrade (listed as next step). Limitation: correlated features can share/duplicate credit.

**Q24. How does the root-cause agent avoid inventing causes?** It follows a fixed six-step SQL plan; evidence rules only fire when a metric moves beyond a threshold; if churn didn't rise it says so; it warns when there are < 15 churn events (noise). Every step's SQL is shown.

**Q25. Why plain HTTPS instead of LangChain?** Fewer dependencies, easy to mock in tests, provider-agnostic (Anthropic/OpenAI/Ollama) and the control flow is simple enough not to need a framework.

### D. Judgement / behavioural
**Q26. What would you do differently?** Add SHAP and XGBoost, a time-based validation (the data supports it only loosely), conversation memory in the copilot, drift monitoring, and run a controlled retention experiment to measure uplift rather than assume a 30% save rate.

**Q27. What's the biggest limitation?** Synthetic, noisy data and an illustrative economic model. I'd be cautious about the absolute dollar figures; the process and evaluation are the transferable part.

**Q28. What did you verify and what didn't you?** Cleaning, SQLite, 37 queries, models, offline copilot and tests were executed; PostgreSQL execution, live LLM calls, ChromaDB and the live Streamlit UI were exercised only via mocks/stubs in the build environment - I verified them myself afterwards *(only if true)*.

**Q29. How would you scale it?** Move features to a scheduled dbt/SQL job, store scores in the warehouse, use pgvector/Chroma with real embeddings, cache SQL results, add RBAC (executive vs support views).

**Q30. Explain it to a non-technical manager.** "It flags who is likely to leave, tells you why in plain words, suggests an action sized to how valuable the customer is, and lets you ask questions without SQL - and it won't make up numbers or change your data."
