"""One command to rebuild everything:   python run_pipeline.py [--skip-models] [--skip-notebooks]"""
import subprocess, sys, time

STEPS = [
    ("Clean raw data",                 [sys.executable, "-m", "src.data_processing.cleaning"], False),
    ("Create database + load",         [sys.executable, "-m", "database.load_data"], False),
    ("Build customer features",        [sys.executable, "-m", "src.features.build_features"], False),
    ("Train churn model",              [sys.executable, "-m", "src.models.churn"], True),
    ("Train segmentation",             [sys.executable, "-m", "src.models.segmentation"], True),
    ("Train CLV model",                [sys.executable, "-m", "src.models.clv"], True),
    ("Write ML outputs to database",   [sys.executable, "-m", "database.load_ml_outputs"], False),
    ("Render PostgreSQL question file",[sys.executable, "-c", "from database import sql_builder as b; b.write_postgres_file('database/sql_business_questions.sql')"], False),
    ("Run the 37 SQL questions",       [sys.executable, "tests/run_sql_questions.py"], False),
    ("Run tests",                      [sys.executable, "tests/test_project.py"], False),
    ("Build + execute notebooks",      [sys.executable, "-m", "tools.build_notebooks"], "nb"),
]

if __name__ == "__main__":
    skip_models = "--skip-models" in sys.argv; skip_nb = "--skip-notebooks" in sys.argv
    for name, cmd, flag in STEPS:
        if (flag is True and skip_models) or (flag == "nb" and skip_nb): print(f"-- skipped: {name}"); continue
        t0 = time.time(); print(f"\n=== {name} ===", flush=True)
        r = subprocess.run(cmd)
        if r.returncode: sys.exit(f"FAILED: {name}")
        print(f"   ({time.time() - t0:.0f}s)")
    print("\nAll done. Start the app with:  streamlit run app/dashboard.py")
