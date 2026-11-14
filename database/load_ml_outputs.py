"""Write model outputs back into the database so SQL / the copilot can query predictions.
   Usage: python -m database.load_ml_outputs   (run after the three models are trained)"""
import sqlite3
import pandas as pd
from src.utils.config import PROCESSED, DATABASE_URL, DB_DIR

TABLES = {
    "ml_churn_scores": ("churn_scores.csv", ["customer_id", "churn_probability", "risk_band"]),
    "ml_customer_segments": ("customer_segments.csv", ["customer_id", "segment_name"]),
    "ml_clv_predictions": ("clv_predictions.csv", ["customer_id", "predicted_clv"]),
}

def main():
    frames = {t: pd.read_csv(PROCESSED / f)[cols] for t, (f, cols) in TABLES.items()}
    if DATABASE_URL.startswith("sqlite"):
        con = sqlite3.connect(DATABASE_URL.replace("sqlite:///", ""))
        for t, df in frames.items():
            df.to_sql(t, con, if_exists="replace", index=False)
            con.execute(f"CREATE INDEX IF NOT EXISTS idx_{t}_cust ON {t}(customer_id)")
            print(f"  {t}: {len(df):,} rows")
        con.commit(); con.close()
    else:
        from sqlalchemy import create_engine
        eng = create_engine(DATABASE_URL)
        for t, df in frames.items():
            df.to_sql(t, eng, if_exists="replace", index=False); print(f"  {t}: {len(df):,} rows")

if __name__ == "__main__":
    main()
