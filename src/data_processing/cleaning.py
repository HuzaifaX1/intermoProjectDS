"""
Data cleaning pipeline for the Netflix Customer Intelligence project.

Every step is documented in the returned `report` dict (written to
reports/data_quality_report.json) so the cleaning decisions are auditable.

Run:  python -m src.data_processing.cleaning
"""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
from src.utils.config import RAW, PROCESSED, REPORTS, SNAPSHOT_DATE

# --------------------------------------------------------------------------- #
# Canonical mappings
# --------------------------------------------------------------------------- #
COUNTRY_MAP = {
    "us": "United States", "usa": "United States", "u.s.a": "United States",
    "united states": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom", "britain": "United Kingdom",
    "united kingdom": "United Kingdom",
    "in": "India", "india": "India", "bharat": "India",
    "ca": "Canada", "canada": "Canada",
    "br": "Brazil", "brazil": "Brazil",
    "de": "Germany", "germany": "Germany",
    "fr": "France", "france": "France",
    "mx": "Mexico", "mexico": "Mexico",
    "jp": "Japan", "japan": "Japan",
    "ph": "Philippines", "philippines": "Philippines",
    "id": "Indonesia", "indonesia": "Indonesia",
    "it": "Italy", "italy": "Italy",
    "ng": "Nigeria", "nigeria": "Nigeria",
    "es": "Spain", "spain": "Spain",
    "za": "South Africa", "south africa": "South Africa",
    "au": "Australia", "australia": "Australia",
    "kr": "South Korea", "s. korea": "South Korea", "south korea": "South Korea",
    "ar": "Argentina", "argentina": "Argentina",
    "pl": "Poland", "poland": "Poland",
    "ae": "United Arab Emirates", "uae": "United Arab Emirates",
    "u.a.e": "United Arab Emirates", "united arab emirates": "United Arab Emirates",
}

DEVICE_MAP = {
    "smart tv": "Smart TV", "smarttv": "Smart TV", "tv": "Smart TV",
    "mobile": "Mobile", "smartphone": "Mobile", "phone": "Mobile",
    "tablet": "Tablet", "ipad": "Tablet",
    "laptop": "Laptop", "desktop": "Laptop", "pc": "Laptop",
    "gaming console": "Gaming Console", "console": "Gaming Console",
    "playstation/xbox": "Gaming Console",
}


def std_country(s: pd.Series) -> pd.Series:
    key = s.astype("string").str.strip().str.lower()
    out = key.map(COUNTRY_MAP)
    unmapped = key.notna() & out.isna()
    if unmapped.any():  # never silently lose data
        raise ValueError(f"Unmapped country values: {sorted(key[unmapped].unique())}")
    return out


def std_device(s: pd.Series) -> pd.Series:
    key = s.astype("string").str.strip().str.lower()
    out = key.map(DEVICE_MAP)
    unmapped = key.notna() & out.isna()
    if unmapped.any():
        raise ValueError(f"Unmapped device values: {sorted(key[unmapped].unique())}")
    return out


def iqr_upper(s: pd.Series, k: float = 3.0) -> float:
    q1, q3 = s.quantile([0.25, 0.75])
    return float(q3 + k * (q3 - q1))


# --------------------------------------------------------------------------- #
# Table-level cleaners
# --------------------------------------------------------------------------- #
def clean_customers(df: pd.DataFrame, viewing: pd.DataFrame, rep: dict) -> pd.DataFrame:
    r = rep["customers"] = {"rows_raw": len(df)}
    df = df.copy()

    # 1. exact duplicates
    n_dup = int(df.duplicated().sum())
    df = df.drop_duplicates()
    assert df.customer_id.is_unique, "duplicate customer_id with differing attributes"
    r["duplicate_rows_removed"] = n_dup

    # 2. country: standardize, then impute from the customer's modal login_location
    df["country"] = std_country(df["country"])
    r["country_missing_raw"] = int(df.country.isna().sum())
    login_mode = (
        viewing.dropna(subset=["login_location"])
        .groupby("customer_id")["login_location"]
        .agg(lambda x: x.mode().iat[0])
    )
    fill = df.loc[df.country.isna(), "customer_id"].map(login_mode)
    df.loc[df.country.isna(), "country"] = fill
    r["country_imputed_from_login_location"] = int(fill.notna().sum())
    df["country"] = df["country"].fillna("Unknown")
    r["country_unknown_after"] = int((df.country == "Unknown").sum())

    # 3. age: implausible -> NaN, impute with median by customer_segment (+ flag)
    bad_age = (df.age < 13) | (df.age > 100)
    r["age_outliers_set_null"] = int(bad_age.sum())
    df.loc[bad_age, "age"] = np.nan
    df["age_was_missing"] = df.age.isna().astype(int)
    r["age_missing_total"] = int(df.age.isna().sum())
    df["age"] = df.groupby("customer_segment")["age"].transform(lambda x: x.fillna(x.median()))
    df["age"] = df["age"].fillna(df["age"].median()).round().astype(int)

    # 4. city / language / blank state
    r["city_missing"] = int(df.city.isna().sum())
    df["city"] = df["city"].fillna("Unknown")
    r["language_missing"] = int(df.preferred_language.isna().sum())
    lang_mode = df.groupby("country")["preferred_language"].agg(
        lambda x: x.mode().iat[0] if x.notna().any() else np.nan)
    df["preferred_language"] = df["preferred_language"].fillna(df["country"].map(lang_mode))
    df["preferred_language"] = df["preferred_language"].fillna("English")
    r["state_or_region_dropped_all_blank"] = bool(df.state_or_region.isna().all())
    df = df.drop(columns=["state_or_region"])

    df["registration_date"] = pd.to_datetime(df["registration_date"])
    r["rows_clean"] = len(df)
    return df.reset_index(drop=True)


def clean_viewing(df: pd.DataFrame, content: pd.DataFrame, rep: dict) -> pd.DataFrame:
    r = rep["viewing_activity"] = {"rows_raw": len(df)}
    df = df.copy()
    df["viewing_date"] = pd.to_datetime(df["viewing_date"])

    # device + location standardization
    df["device_type"] = std_device(df["device_type"])
    df["login_location"] = std_country(df["login_location"])

    # missing device -> customer's modal device, else "Unknown"
    r["device_missing"] = int(df.device_type.isna().sum())
    cust_dev = df.dropna(subset=["device_type"]).groupby("customer_id")["device_type"].agg(
        lambda x: x.mode().iat[0])
    m = df.device_type.isna()
    df.loc[m, "device_type"] = df.loc[m, "customer_id"].map(cust_dev)
    df["device_type"] = df["device_type"].fillna("Unknown")

    # missing completion% -> median by content_type
    r["completion_missing"] = int(df.completion_percentage.isna().sum())
    ctype = df["content_id"].map(content.set_index("content_id")["content_type"])
    df["completion_percentage"] = df["completion_percentage"].fillna(
        df.groupby(ctype)["completion_percentage"].transform("median"))

    # watch-time outliers: winsorize at Q3 + 3*IQR
    cap = iqr_upper(df["watch_duration_minutes"])
    out = df["watch_duration_minutes"] > cap
    r["watch_cap_minutes"] = round(cap, 1)
    r["watch_outliers_capped"] = int(out.sum())
    df["watch_outlier_flag"] = out.astype(int)
    df["watch_duration_minutes"] = df["watch_duration_minutes"].clip(upper=cap).round().astype(int)

    # session length must be >= watch length (session includes navigation/pauses)
    bad = df.session_duration_minutes < df.watch_duration_minutes
    r["session_lt_watch_fixed"] = int(bad.sum())
    scap = iqr_upper(df["session_duration_minutes"])
    r["session_cap_minutes"] = round(scap, 1)
    r["session_outliers_capped"] = int((df.session_duration_minutes > scap).sum())
    df["session_duration_minutes"] = df["session_duration_minutes"].clip(upper=scap)
    df["session_duration_minutes"] = np.maximum(
        df["session_duration_minutes"], df["watch_duration_minutes"]).round().astype(int)

    df["completion_percentage"] = df["completion_percentage"].clip(0, 100)
    r["rows_clean"] = len(df)
    return df


def resolve_payment_subscription(pay: pd.DataFrame, subs: pd.DataFrame, rep: dict) -> pd.Series:
    """Match each payment to the customer's subscription window covering payment_date."""
    s = subs[["subscription_id", "customer_id", "subscription_start_date", "subscription_end_date"]].copy()
    s["end"] = s["subscription_end_date"].fillna(pd.Timestamp("2100-01-01"))
    s = s.rename(columns={"subscription_start_date": "start"})
    p = pay[["payment_id", "customer_id", "payment_date"]].copy()
    merged = p.merge(s[["subscription_id", "customer_id", "start", "end"]], on="customer_id", how="left")
    ok = (merged.payment_date >= merged.start) & (merged.payment_date <= merged.end)
    matched = merged[ok].sort_values(["payment_id", "start"], ascending=[True, False]) \
        .drop_duplicates("payment_id")  # boundary dates: prefer the later (newer) segment
    res = p.merge(matched[["payment_id", "subscription_id"]], on="payment_id", how="left")

    # Fallback: payment dated just outside any window -> nearest subscription of that customer
    miss = res.subscription_id.isna()
    rep["payments"]["subscription_matched_by_window"] = int((~miss).sum())
    if miss.any():
        cand = merged[merged.payment_id.isin(res.loc[miss, "payment_id"])].copy()
        cand["gap"] = np.minimum((cand.payment_date - cand.start).abs(),
                                 (cand.payment_date - cand.end).abs())
        near = cand.sort_values("gap").drop_duplicates("payment_id").set_index("payment_id")["subscription_id"]
        res.loc[miss, "subscription_id"] = res.loc[miss, "payment_id"].map(near)
    rep["payments"]["subscription_matched_by_nearest_fallback"] = int(miss.sum())
    rep["payments"]["subscription_unresolved"] = int(res.subscription_id.isna().sum())
    return res.set_index("payment_id").loc[pay["payment_id"], "subscription_id"].values


def clean_payments(df: pd.DataFrame, subs: pd.DataFrame, plans: pd.DataFrame, rep: dict) -> pd.DataFrame:
    r = rep["payments"] = {"rows_raw": len(df)}
    df = df.copy()
    df["payment_date"] = pd.to_datetime(df["payment_date"])
    df["subscription_id"] = resolve_payment_subscription(df, subs, rep)

    # Amount anomalies: expected amount is the subscription's monthly_price.
    exp = df["subscription_id"].map(subs.set_index("subscription_id")["monthly_price"])
    df["expected_amount"] = exp
    ratio = df["amount"] / exp
    anomalous = (df["amount"] == 0) | (ratio > 1.5) | (ratio < 0.99)
    # classify so analysts can see what kind of anomaly it was
    kind = np.select(
        [df["amount"] == 0, ratio > 1.5, ratio < 0.99],
        ["zero_amount", "inflated_amount", "prorated_or_discounted"], default="")
    df["amount_anomaly_type"] = kind
    r["amount_anomalies"] = {k: int(v) for k, v in pd.Series(kind[kind != ""]).value_counts().items()}
    r["amount_anomalies_total"] = int(anomalous.sum())
    df["amount_raw"] = df["amount"]
    # Strategy: inflated/zero amounts are data-entry errors -> restore expected price.
    # Prorated (<price but >0) are legitimate -> keep, but flagged.
    fix = (df["amount"] == 0) | (ratio > 1.5)
    df.loc[fix, "amount"] = exp[fix]
    r["amount_restored_to_expected_price"] = int(fix.sum())
    r["rows_clean"] = len(df)
    return df


def clean_tickets(df: pd.DataFrame, rep: dict) -> pd.DataFrame:
    r = rep["support_tickets"] = {"rows_raw": len(df)}
    df = df.copy()
    parsed = pd.to_datetime(df["ticket_date"], errors="coerce", format="%Y-%m-%d")
    r["invalid_dates"] = int((parsed.isna() & df.ticket_date.notna()).sum())
    r["invalid_date_examples"] = df.loc[parsed.isna() & df.ticket_date.notna(), "ticket_date"].unique().tolist()[:3]
    df["ticket_date_valid"] = parsed.notna().astype(int)
    df["ticket_date"] = parsed          # NaT preserved: we do NOT invent a date
    r["pending_without_csat_expected"] = int(df.customer_satisfaction_score.isna().sum())
    r["resolution_outliers_capped"] = 0
    cap = iqr_upper(df["resolution_time_hours"].dropna())
    out = df["resolution_time_hours"] > cap
    r["resolution_cap_hours"] = round(cap, 1)
    r["resolution_outliers_capped"] = int(out.sum())
    df["resolution_time_hours"] = df["resolution_time_hours"].clip(upper=cap)
    r["rows_clean"] = len(df)
    return df


def clean_feedback(df: pd.DataFrame, rep: dict) -> pd.DataFrame:
    """sentiment_label is ~7% mislabeled -> validate against rating, keep both."""
    r = rep["customer_feedback"] = {"rows_raw": len(df)}
    df = df.copy()
    df["feedback_date"] = pd.to_datetime(df["feedback_date"])
    derived = np.select([df.rating <= 2, df.rating == 3], ["Negative", "Neutral"], default="Positive")
    df["sentiment_from_rating"] = derived
    df["sentiment_mismatch"] = (df["sentiment_label"] != df["sentiment_from_rating"]).astype(int)
    r["sentiment_label_disagrees_with_rating"] = int(df.sentiment_mismatch.sum())
    r["sentiment_mismatch_pct"] = round(100 * df.sentiment_mismatch.mean(), 2)
    # 'sentiment_validated' is the column downstream code should use
    df["sentiment_validated"] = df["sentiment_from_rating"]
    r["rows_clean"] = len(df)
    return df


def clean_subscriptions(df: pd.DataFrame, plans: pd.DataFrame, rep: dict) -> pd.DataFrame:
    r = rep["subscriptions"] = {"rows_raw": len(df)}
    df = df.copy()
    for c in ["subscription_start_date", "subscription_end_date", "cancellation_date"]:
        df[c] = pd.to_datetime(df[c])
    df["auto_renew"] = df["auto_renew"].astype(bool)
    plan_price = df["plan_id"].map(plans.set_index("plan_id")["monthly_price"])
    mism = (plan_price - df["monthly_price"]).abs() > 0.005
    r["monthly_price_differs_from_plan_catalog"] = int(mism.sum())
    r["note"] = ("monthly_price kept as the price actually charged for that segment; "
                 "mismatches are flagged in price_matches_plan, not overwritten")
    df["price_matches_plan"] = (~mism).astype(int)
    same = df.sort_values(["customer_id", "subscription_start_date"]).groupby("customer_id").plan_id.transform("nunique") == 1
    multi = df.groupby("customer_id").subscription_id.transform("count") > 1
    r["plan_change_rows_with_same_plan"] = int((same & multi).sum())
    r["rows_clean"] = len(df)
    return df


# --------------------------------------------------------------------------- #
def run() -> dict:
    rep: dict = {"snapshot_date": SNAPSHOT_DATE}
    raw = {t: pd.read_csv(RAW / f"{t}.csv") for t in
           ["customers", "subscription_plans", "subscriptions", "content", "viewing_activity",
            "payments", "support_tickets", "customer_feedback", "churn_labels"]}

    viewing = clean_viewing(raw["viewing_activity"], raw["content"], rep)
    customers = clean_customers(raw["customers"], viewing, rep)
    plans = raw["subscription_plans"]
    subs = clean_subscriptions(raw["subscriptions"], plans, rep)
    payments = clean_payments(raw["payments"], subs, plans, rep)
    tickets = clean_tickets(raw["support_tickets"], rep)
    feedback = clean_feedback(raw["customer_feedback"], rep)
    churn = raw["churn_labels"].copy()
    churn["churned"] = churn["churned"].astype(bool)
    churn["churn_date"] = pd.to_datetime(churn["churn_date"])
    content = raw["content"]

    out = dict(customers=customers, subscription_plans=plans, subscriptions=subs, content=content,
               viewing_activity=viewing, payments=payments, support_tickets=tickets,
               customer_feedback=feedback, churn_labels=churn)

    # referential integrity audit
    ids = set(customers.customer_id)
    rep["referential_integrity"] = {
        t: int((~out[t].customer_id.isin(ids)).sum())
        for t in ["subscriptions", "viewing_activity", "payments", "support_tickets",
                  "customer_feedback", "churn_labels"]}
    rep["referential_integrity"]["viewing_unknown_content"] = int((~viewing.content_id.isin(content.content_id)).sum())
    rep["customers_without_churn_label"] = int((~customers.customer_id.isin(churn.customer_id)).sum())

    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
    (REPORTS / "data_quality_report.json").write_text(json.dumps(rep, indent=2, default=str))
    return rep


if __name__ == "__main__":
    rep = run()
    print(json.dumps(rep, indent=2, default=str))
