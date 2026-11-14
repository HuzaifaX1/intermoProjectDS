"""Central configuration: paths, snapshot date, constants."""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"
DB_DIR = ROOT / "database"
LOG_DIR = ROOT / "logs"
for p in (PROCESSED, MODELS, REPORTS, LOG_DIR):
    p.mkdir(parents=True, exist_ok=True)

# The dataset's "today": last viewing_activity date in the data (see EDA).
SNAPSHOT_DATE = "2026-06-30"
RANDOM_STATE = 42

# Database: PostgreSQL in production, SQLite fallback so everything runs with zero setup.
# e.g. DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/netflix_ci
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DB_DIR / 'netflix_ci.db').as_posix()}")

TABLES = [  # FK-safe load order
    "customers", "subscription_plans", "subscriptions", "content",
    "viewing_activity", "payments", "support_tickets", "customer_feedback", "churn_labels",
]
