"""Shared helpers for the three ML tasks."""
from __future__ import annotations
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from src.utils.config import PROCESSED, REPORTS

FIG = REPORTS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

ID, TARGET = "customer_id", "churned"
CATEGORICAL = ["gender", "country", "acquisition_channel", "customer_segment",
               "preferred_language", "current_plan"]
# Not usable as predictors for churn: id, target, derived-from-target, and the CLV target/engagement tier label
CHURN_EXCLUDE = [ID, TARGET, "customer_lifetime_value", "engagement_tier"]
# CLV model: exclude the target and anything computed from payments (otherwise it is an identity)
CLV_EXCLUDE = [ID, TARGET, "customer_lifetime_value", "engagement_tier", "payment_attempts",
               "failed_payment_count", "failed_payment_rate", "failed_payments_90d",
               "failed_in_last3_payments", "billing_anomaly_count", "n_payment_methods"]


def load_features() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "customer_features.csv")


def savefig(name: str):
    plt.tight_layout()
    path = FIG / f"{name}.png"
    plt.savefig(path, dpi=130, bbox_inches="tight")
    plt.close()
    return path


def dump_json(obj, name: str):
    (REPORTS / name).write_text(json.dumps(obj, indent=2, default=float))
