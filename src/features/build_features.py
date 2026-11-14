"""
Customer-level feature table (one row per customer) computed AS OF the snapshot date.

LEAKAGE POLICY (documented because the label table is an outcome table):
  * NEVER used as features: churn_labels.*, subscription_status, cancellation_date/reason,
    subscription_end_date of the last segment.  They are consequences of churn.
  * Behavioural features use the full observation window up to the snapshot. In this synthetic
    dataset viewing/payments continue after churn_date for churned customers, so truncating windows
    at churn_date would make window LENGTH a proxy for the label (a worse leak).

Run:  python -m src.features.build_features
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from src.utils.config import PROCESSED, SNAPSHOT_DATE

SNAP = pd.Timestamp(SNAPSHOT_DATE)


def _load():
    t = {n: pd.read_csv(PROCESSED / f"{n}.csv") for n in
         ["customers", "subscription_plans", "subscriptions", "content", "viewing_activity",
          "payments", "support_tickets", "customer_feedback", "churn_labels"]}
    for n, cols in {"customers": ["registration_date"], "viewing_activity": ["viewing_date"],
                    "payments": ["payment_date"], "support_tickets": ["ticket_date"],
                    "customer_feedback": ["feedback_date"],
                    "subscriptions": ["subscription_start_date", "subscription_end_date"]}.items():
        for c in cols:
            t[n][c] = pd.to_datetime(t[n][c])
    return t


def _slope(y: np.ndarray) -> np.ndarray:
    """Least-squares slope of each row of y (n_customers x n_months) against 0..m-1."""
    x = np.arange(y.shape[1], dtype=float)
    xc = x - x.mean()
    return (y - y.mean(axis=1, keepdims=True)) @ xc / (xc ** 2).sum()


def build() -> pd.DataFrame:
    t = _load()
    cu = t["customers"].copy()
    f = cu[["customer_id", "age", "gender", "country", "acquisition_channel",
            "customer_segment", "preferred_language", "age_was_missing"]].copy()
    f["customer_tenure_days"] = (SNAP - cu["registration_date"]).dt.days

    # ---------------- subscription (current segment + history) ----------------
    s = t["subscriptions"].sort_values(["customer_id", "subscription_start_date"])
    last = s.groupby("customer_id").tail(1).set_index("customer_id")
    plan_price = t["subscription_plans"].set_index("monthly_price")["plan_name"]
    f["current_plan"] = f.customer_id.map(last["monthly_price"].map(plan_price))   # effective plan (by price)
    f["monthly_price"] = f.customer_id.map(last["monthly_price"])
    f["auto_renew"] = f.customer_id.map(last["auto_renew"]).astype(int)
    f["plan_changes"] = f.customer_id.map(s.groupby("customer_id").size() - 1).fillna(0).astype(int)

    # ---------------- viewing ----------------
    v = t["viewing_activity"].merge(t["content"][["content_id", "genre", "content_type"]], on="content_id")
    v["month"] = v.viewing_date.dt.to_period("M")
    g = v.groupby("customer_id")
    vf = pd.DataFrame({
        "total_sessions": g.size(),
        "total_watch_minutes": g.watch_duration_minutes.sum(),
        "avg_watch_time_per_session": g.watch_duration_minutes.mean(),
        "avg_completion_pct": g.completion_percentage.mean(),
        "avg_session_minutes": g.session_duration_minutes.mean(),
        "distinct_titles": g.content_id.nunique(),
        "genre_diversity": g.genre.nunique(),
        "n_devices": g.device_type.nunique(),
        "mobile_share": g.device_type.apply(lambda x: (x == "Mobile").mean()),
        "last_view_date": g.viewing_date.max(),
        "active_months": g.month.nunique(),
        "long_session_share": g.watch_duration_minutes.apply(lambda x: (x >= 90).mean()),
    })
    vf["days_since_last_activity"] = (SNAP - vf.last_view_date).dt.days
    vf["login_frequency"] = vf.total_sessions / vf.active_months          # sessions per active month
    vf = vf.drop(columns="last_view_date")

    months = pd.period_range("2025-07", "2026-06", freq="M")
    mm = v.pivot_table(index="customer_id", columns="month", values="watch_duration_minutes",
                       aggfunc="sum", fill_value=0).reindex(columns=months, fill_value=0)
    mm = mm.reindex(f.customer_id, fill_value=0)
    arr = mm.to_numpy(dtype=float)
    mt = pd.DataFrame(index=mm.index)
    mt["monthly_watch_trend"] = _slope(arr[:, -6:])                              # min/month, last 6 months
    mt["watch_last_30d"] = v[v.viewing_date > SNAP - pd.Timedelta(days=30)].groupby("customer_id").watch_duration_minutes.sum().reindex(mm.index).fillna(0)
    mt["watch_last_90d"] = v[v.viewing_date > SNAP - pd.Timedelta(days=90)].groupby("customer_id").watch_duration_minutes.sum().reindex(mm.index).fillna(0)
    rec, prior = arr[:, -3:].sum(1), arr[:, -9:-3].mean(1) * 3                   # last 3 months vs avg of 3 months before
    mt["watch_recent_vs_prior_ratio"] = np.where(prior > 0, rec / np.maximum(prior, 1e-9), np.nan)
    mt["months_active_last6"] = (arr[:, -6:] > 0).sum(1)
    # finer recency windows - EDA showed the last ~60 days carry most of the churn signal
    mt["watch_last_14d"] = v[v.viewing_date > SNAP - pd.Timedelta(days=14)].groupby("customer_id").watch_duration_minutes.sum().reindex(mm.index).fillna(0)
    mt["watch_last_60d"] = v[v.viewing_date > SNAP - pd.Timedelta(days=60)].groupby("customer_id").watch_duration_minutes.sum().reindex(mm.index).fillna(0)
    mt["sessions_last_60d"] = v[v.viewing_date > SNAP - pd.Timedelta(days=60)].groupby("customer_id").size().reindex(mm.index).fillna(0)
    f = f.merge(vf, left_on="customer_id", right_index=True, how="left") \
         .merge(mt, left_on="customer_id", right_index=True, how="left")

    # ---------------- payments ----------------
    p = t["payments"]
    pg = p.groupby("customer_id")
    pf = pd.DataFrame({
        "payment_attempts": pg.size(),
        "failed_payment_count": pg.payment_status.apply(lambda x: (x == "Failed").sum()),
        "n_payment_methods": pg.payment_method.nunique(),
        "billing_anomaly_count": pg.amount_anomaly_type.apply(lambda x: x.notna().sum()),
    })
    pf["failed_payment_rate"] = pf.failed_payment_count / pf.payment_attempts
    pmax = p.payment_date.max()
    rp = p[p.payment_date > pmax - pd.Timedelta(days=90)]
    pf["failed_payments_90d"] = rp[rp.payment_status == "Failed"].groupby("customer_id").size()
    last3 = p.sort_values("payment_date").groupby("customer_id").tail(3)
    pf["failed_in_last3_payments"] = last3[last3.payment_status == "Failed"].groupby("customer_id").size()
    ok = p[p.payment_status == "Success"].groupby("customer_id").amount.sum()
    pf["customer_lifetime_value"] = ok
    f = f.merge(pf, left_on="customer_id", right_index=True, how="left")

    # ---------------- support ----------------
    tk = t["support_tickets"]
    tg = tk.groupby("customer_id")
    tf = pd.DataFrame({
        "support_ticket_count": tg.size(),
        "avg_customer_satisfaction": tg.customer_satisfaction_score.mean(),
        "low_csat_ticket_count": tg.customer_satisfaction_score.apply(lambda x: (x <= 2).sum()),
        "avg_resolution_hours": tg.resolution_time_hours.mean(),
        "unresolved_ticket_count": tg.ticket_status.apply(lambda x: x.isin(["Pending", "Escalated"]).sum()),
        "billing_ticket_share": tg.issue_category.apply(lambda x: (x == "Billing & Payments").mean()),
        "high_priority_ticket_count": tg.priority.apply(lambda x: x.isin(["High", "Critical"]).sum()),
    })
    tf["tickets_last_90d"] = tk[tk.ticket_date > SNAP - pd.Timedelta(days=90)].groupby("customer_id").size()
    f = f.merge(tf, left_on="customer_id", right_index=True, how="left")

    # ---------------- feedback ----------------
    fb = t["customer_feedback"]
    fg = fb.groupby("customer_id")
    ff = pd.DataFrame({"feedback_count": fg.size(), "avg_feedback_rating": fg.rating.mean(),
                       "negative_feedback_share": fg.sentiment_validated.apply(lambda x: (x == "Negative").mean())})
    f = f.merge(ff, left_on="customer_id", right_index=True, how="left")

    # ---------------- fill structural zeros (no activity = 0, not missing) ----------------
    zero_cols = ["total_sessions", "total_watch_minutes", "distinct_titles", "genre_diversity", "n_devices",
                 "active_months", "login_frequency", "watch_last_30d", "watch_last_90d", "months_active_last6", "watch_last_14d", "watch_last_60d", "sessions_last_60d",
                 "payment_attempts", "failed_payment_count", "failed_payments_90d", "failed_in_last3_payments",
                 "billing_anomaly_count", "support_ticket_count", "low_csat_ticket_count", "unresolved_ticket_count",
                 "high_priority_ticket_count", "tickets_last_90d", "feedback_count", "long_session_share", "mobile_share",
                 "failed_payment_rate", "billing_ticket_share", "negative_feedback_share", "monthly_watch_trend",
                 "avg_watch_time_per_session", "avg_session_minutes", "avg_completion_pct", "customer_lifetime_value",
                 "n_payment_methods"]
    f[zero_cols] = f[zero_cols].fillna(0)
    f["days_since_last_activity"] = f["days_since_last_activity"].fillna(365)          # never watched
    f["watch_recent_vs_prior_ratio"] = f["watch_recent_vs_prior_ratio"].fillna(1.0)
    f["has_tickets"] = (f.support_ticket_count > 0).astype(int)
    f["has_feedback"] = (f.feedback_count > 0).astype(int)
    # no tickets/feedback -> neutral imputation + indicator (never fabricate a bad score)
    f["avg_customer_satisfaction"] = f["avg_customer_satisfaction"].fillna(f["avg_customer_satisfaction"].median())
    f["avg_resolution_hours"] = f["avg_resolution_hours"].fillna(f["avg_resolution_hours"].median())
    f["avg_feedback_rating"] = f["avg_feedback_rating"].fillna(f["avg_feedback_rating"].median())

    # ---------------- composite engagement score (0-100) ----------------
    def pct(s): return s.rank(pct=True)
    f["engagement_score"] = (100 * (0.4 * (1 - pct(f.days_since_last_activity)) +
                                    0.3 * pct(f.login_frequency) +
                                    0.3 * pct(f.avg_watch_time_per_session))).round(1)
    f["engagement_tier"] = pd.cut(f.engagement_score, [-1, 33, 66, 101], labels=["Low", "Medium", "High"])

    # ---------------- target (kept in the table for modelling, never used as a feature) ----------------
    f = f.merge(t["churn_labels"][["customer_id", "churned"]], on="customer_id", how="left")
    f["churned"] = f["churned"].astype(int)
    return f


if __name__ == "__main__":
    df = build()
    df.to_csv(PROCESSED / "customer_features.csv", index=False)
    print(df.shape, "churn rate", round(df.churned.mean(), 4))
    print(df.isna().sum()[df.isna().sum() > 0])
    print(df.describe().T[["mean", "min", "max"]].round(2).to_string())
