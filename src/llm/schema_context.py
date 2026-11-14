"""Schema + business-rule context handed to the LLM for text-to-SQL."""
from __future__ import annotations
from src.database import db
from src.utils.config import SNAPSHOT_DATE

DESCRIPTIONS = {
    "customers": "one row per customer (demographics, country, acquisition_channel, customer_segment)",
    "subscription_plans": "plan catalogue: Basic / Standard / Premium",
    "subscriptions": "subscription segments; a customer has 1-2 rows (2 = plan change)",
    "content": "title catalogue (genre, content_type, ...)",
    "viewing_activity": "one row per viewing session (watch_duration_minutes, completion_percentage, device_type)",
    "payments": "billing transactions (payment_status Success/Failed); amount is the cleaned amount",
    "support_tickets": "support tickets with free text, category, resolution time, CSAT (1-5)",
    "customer_feedback": "reviews with rating 1-5; use sentiment_validated (sentiment_label is noisy)",
    "churn_labels": "1:1 outcome table: churned (boolean), churn_date, churn_reason",
    "ml_churn_scores": "model output: churn_probability (0-1) and risk_band per customer",
    "ml_customer_segments": "K-Means segment_name per customer",
    "ml_clv_predictions": "predicted_clv per customer",
}


def business_rules() -> str:
    d = "SQLite" if db.IS_SQLITE else "PostgreSQL"
    dates = ("use strftime('%Y-%m', col), date(col,'-30 day'), date('now') is NOT meaningful - use the snapshot date" if db.IS_SQLITE
             else "use DATE_TRUNC('month', col), col + INTERVAL '30 days', TO_CHAR(col,'YYYY-MM')")
    return f"""Dialect: {d} ({dates}).
Snapshot ("today") date is {SNAPSHOT_DATE}. Never use NOW()/CURRENT_DATE; hard-code '{SNAPSHOT_DATE}' when you need 'today'.
Active customer = churn_labels.churned = FALSE. Churn rate = AVG of churned (as 0/1) x 100.
viewing_activity covers 2025-07-01..2026-06-30; payments cover 2019-01-01..2026-05-31; churn_date covers 2025-10..2026-06.
Revenue = SUM(payments.amount) WHERE payment_status = 'Success'.
Plan name: join subscription_plans sp ON sp.monthly_price = subscriptions.monthly_price (plan_id on 'Plan Changed' rows is unreliable).
Current subscription of a customer = the row with the latest subscription_start_date.
Use ONLY the tables/columns listed. Return a single SELECT (or WITH ... SELECT). Always add LIMIT for row-level lists."""


def schema_text() -> str:
    sch = db.schema()
    lines = []
    for t, cols in sch.items():
        lines.append(f"- {t}({', '.join(cols)})  -- {DESCRIPTIONS.get(t, '')}")
    return "\n".join(lines)
