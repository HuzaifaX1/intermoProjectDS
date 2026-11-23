"""Runs the whole pipeline in order. Prerequisite: data/raw/creditcard.csv (see data/raw/README.md).
Usage: python scripts/run_all.py            (real run)
       FRAUD_SMOKE_TEST=1 python scripts/run_all.py   (dry run on the synthetic stand-in file only)
Steps: notebooks 01+02 -> SQL check (SQLite fallback) -> Excel workbook -> dashboard -> KPI reconciliation -> report tables."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
steps = ["scripts/run_notebooks.py", "scripts/sql_check_sqlite.py", "excel/build_workbook.py", "dashboard/build_dashboard.py",
         "scripts/dashboard_vs_curve.py", "scripts/make_report_tables.py"]
for s in steps:
    print(f"\n>>> {s}")
    r = subprocess.run([sys.executable, str(ROOT / s)], cwd=ROOT)
    if r.returncode:
        sys.exit(f"STOPPED: {s} failed")
print("\nAll steps finished. Next: run the .sql files in PostgreSQL, finish memos, record walkthrough.")
