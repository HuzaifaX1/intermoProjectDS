# fraud-risk-analytics  -  Visa Payments Risk & Fraud Analytics

> Rename the repo to `fraud-risk-analytics-<yourname>` before submitting (brief Section 18).

## Project summary  *(write your own 5 lines here)*
1. Goal: ...
2. Data: Kaggle "Credit Card Fraud Detection" (284,807 transactions, 492 fraud), anonymised PCA features V1-V28.
3. Week 1: leak-free preparation and out-of-fold fraud scoring in Python.
4. Weeks 2-3: SQL risk layer and Excel statistical engine.
5. Week 4: Risk Command Dashboard with a live threshold slider.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# put creditcard.csv into data/raw/  (see data/raw/README.md)
python scripts/build_notebooks.py                          # (re)generates the two notebooks
python scripts/run_all.py                                  # runs everything below, in order
```
`run_all.py` = notebooks 01+02 -> SQL check -> Excel workbook -> dashboard -> KPI reconciliation -> report tables.
Dry run without the real file: `python scripts/make_synthetic_dryrun_data.py data/raw/creditcard.csv 30000` then
`FRAUD_SMOKE_TEST=1 python scripts/run_all.py`  (**synthetic data - never report numbers from it**).

## How to run each week
| Week | Step | Command / file |
|---|---|---|
| 1 | Notebooks (Jupyter: *Restart & Run All*) | `notebooks/01_data_preparation.ipynb`, `notebooks/02_risk_scoring.ipynb` or `python scripts/run_notebooks.py` |
| 2 | Database: PostgreSQL 15+ | `psql -d fraud_risk -f sql/00_schema_and_load.sql` then `01`, `02`, `02b` (reference only), `03`, `04` |
| 2 | No database handy (fallback + evidence CSVs) | `python scripts/sql_check_sqlite.py` -> `reports/sql_results/` |
| 3 | Excel | `python excel/build_workbook.py` -> `excel/Fraud_Statistical_Analysis.xlsx` (open in Excel 365 / 2024) |
| 4 | Dashboard | open `dashboard/Risk_Command_Dashboard.html`; Power BI build: `dashboard/POWERBI_BUILD_GUIDE.md` + `powerbi_measures.dax` |
| 4 | KPI check vs threshold_curve.csv | `python scripts/dashboard_vs_curve.py` -> `reports/w4_kpi_reconciliation.md` |

MySQL 8: see brief Section 10.7 (`::numeric`, `generate_series`, `FILTER`, `NULLS LAST`, `DATE_TRUNC` need the listed replacements).

## Golden numbers  *(paste from Notebook 02, Cell 5 after your real run - every tool must reproduce them)*
| Metric | Value |
|---|---|
| Transactions | _fill in_ |
| Fraud count | _fill in_ |
| Total fraud loss | _fill in_ |

## Key findings *(your own 5 bullets)* / Recommended threshold *(with trade-offs)* / Walkthrough video *(link)*

## Repository layout
```
data/raw (git-ignored) | data/processed | notebooks | models | src/smote_lite.py (fallback when imbalanced-learn is missing)
sql (00,01,02,02b,03,04) | excel | dashboard | reports (+ screenshots, sql_results) | scripts
```

## Honest status of this build
| Item | Status |
|---|---|
| Notebooks 01/02 (brief code + evidence plots + elbow/silhouette stretch) | Executed top-to-bottom on a synthetic stand-in file; **not yet run on the real Kaggle file** |
| SQL 00-04 | Logic identical to the brief (checked). Q1, Q2 (with an injected burst) and Q3 verified through a SQLite translation, incl. a pandas cross-check of Query 1. **Not run on PostgreSQL**; 02b cannot run on this dataset (no timestamps/merchants) |
| Excel workbook | Generated with live formulas exactly as in the brief (LET/FILTER/SORT/TAKE/HSTACK/XLOOKUP); opens in LibreOffice. **Dynamic-array formulas not verified in Excel 365** - open it, check the Reconciliation block on `Notes`, and the 4 Top50 test cases. Scroll-bar slider must be added by hand (Developer tab) |
| Dashboard | HTML version tested in a browser (3 pages, slider, KPIs, spikes, drill-through). **No .pbix/.twbx** - use the Power BI guide |
| Memos, final report, video, git history | **Yours to write** - the brief requires your own words. `make_report_tables.py` fills in the tables only |
| Stretch goals | Done: elbow + silhouette. Not done: SHAP, calibration, SMOTE vs class-weights, second BI tool, live DB connection |
