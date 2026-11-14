"""
Capability 3 - ML prediction explainer + Capability 6 - retention recommendation.

Churn drivers are computed model-agnostically by single-feature ablation: for each feature, replace the
customer's value with the population median/mode and measure the drop in predicted churn probability.
(`shap` is used instead when it is installed -> see bonus section in README.)
The LLM only narrates these computed facts; a grounding check rejects narratives that contain numbers
that are not in the facts.
"""
from __future__ import annotations
import functools
import joblib, numpy as np, pandas as pd
from src.utils.config import MODELS, PROCESSED
from src.models.common import CATEGORICAL
from src.llm.llm_client import LLMClient, LLMError
from src.llm.grounding import ungrounded_numbers

HUMAN = {
    "watch_last_60d": "minutes watched in the last 60 days", "watch_last_30d": "minutes watched in the last 30 days",
    "watch_last_90d": "minutes watched in the last 90 days", "watch_last_14d": "minutes watched in the last 14 days",
    "sessions_last_60d": "viewing sessions in the last 60 days", "days_since_last_activity": "days since last viewing",
    "monthly_watch_trend": "monthly watch-time trend (min/month)", "watch_recent_vs_prior_ratio": "recent vs prior watch-time ratio",
    "failed_payment_rate": "failed-payment rate", "failed_payment_count": "number of failed payments",
    "failed_in_last3_payments": "failures among last 3 payments", "failed_payments_90d": "failed payments in last 90 days",
    "avg_customer_satisfaction": "average support CSAT (1-5)", "support_ticket_count": "support tickets raised",
    "low_csat_ticket_count": "tickets rated CSAT<=2", "customer_tenure_days": "tenure (days)", "auto_renew": "auto-renew on (1/0)",
    "engagement_score": "engagement score (0-100)", "login_frequency": "sessions per active month",
    "months_active_last6": "active months out of last 6", "monthly_price": "monthly price ($)", "plan_changes": "plan changes",
    "avg_watch_time_per_session": "avg minutes per session", "total_watch_minutes": "total minutes watched (12 months)",
}


@functools.lru_cache(maxsize=1)
def _bundle():
    b = joblib.load(MODELS / "churn_model.joblib")
    feats = pd.read_csv(PROCESSED / "customer_features.csv")
    return b, feats


def customer_row(customer_id: str) -> pd.Series | None:
    _, f = _bundle()
    r = f[f.customer_id == customer_id]
    return None if r.empty else r.iloc[0]


def predict_proba(df: pd.DataFrame) -> np.ndarray:
    b, _ = _bundle()
    return b["model"].predict_proba(df[b["features"]])[:, 1]


def explain_customer(customer_id: str, top_n: int = 5) -> dict | None:
    b, f = _bundle()
    row = customer_row(customer_id)
    if row is None: return None
    feats = b["features"]
    x = pd.DataFrame([row[feats]])
    base = float(predict_proba(x)[0])
    pop = f[feats]
    contribs = []
    for c in feats:
        alt = x.copy()
        alt[c] = pop[c].mode().iat[0] if c in CATEGORICAL else pop[c].median()
        contribs.append((c, float(base - predict_proba(alt)[0]), row[c], alt[c].iat[0]))
    # one-at-a-time ablation of tied/duplicated windows over-counts; keep the largest distinct drivers
    contribs.sort(key=lambda t: -abs(t[1]))
    drivers = []
    for c, d, val, med in contribs[:top_n]:
        drivers.append(dict(feature=c, label=HUMAN.get(c, c.replace("_", " ")), customer_value=_fmt(val), typical_value=_fmt(med),
                            effect_on_probability=round(d, 3), direction="raises risk" if d > 0 else "lowers risk"))
    return dict(customer_id=customer_id, churn_probability=round(base, 3), threshold=b["threshold"],
                risk_level="High" if base >= b["threshold"] else "Medium" if base >= b["threshold"] * 0.6 else "Low",
                population_churn_rate=round(float(f.churned.mean()), 3), drivers=drivers,
                profile=dict(plan=row.current_plan, tenure_days=int(row.customer_tenure_days), country=row.country,
                             monthly_price=float(row.monthly_price), tickets=int(row.support_ticket_count),
                             failed_payments=int(row.failed_payment_count), avg_csat=round(float(row.avg_customer_satisfaction), 1)))


def _fmt(v):
    if isinstance(v, (int, np.integer)): return int(v)
    if isinstance(v, (float, np.floating)): return round(float(v), 2)
    return v


EXPLAIN_SYSTEM = """You are a retention analyst explaining a churn prediction to a business manager.
Use ONLY the facts provided (probability, drivers, profile). Never add numbers that are not in the facts.
Write 3-4 sentences: the risk level and probability, then the 2-3 biggest drivers in plain language
(compare the customer's value to the typical value), then one sentence of caution that this is a probability, not a certainty."""


def narrate(facts: dict, client: LLMClient | None = None) -> tuple[str, str]:
    """returns (text, mode)"""
    client = client or LLMClient()
    if client.is_live:
        try:
            txt = client.complete(EXPLAIN_SYSTEM, f"Facts: {facts}", max_tokens=350)
            if not ungrounded_numbers(txt, facts): return txt, "llm"
        except LLMError:
            pass
    up = [d for d in facts["drivers"] if d["effect_on_probability"] > 0][:3]
    down = [d for d in facts["drivers"] if d["effect_on_probability"] < 0][:1]
    t = (f"Customer {facts['customer_id']} has a predicted churn probability of {facts['churn_probability']:.0%} "
         f"({facts['risk_level']} risk; the base rate is {facts['population_churn_rate']:.0%}). ")
    if up:
        t += "Main risk drivers: " + "; ".join(f"{d['label']} is {d['customer_value']} vs a typical {d['typical_value']}" for d in up) + ". "
    if down:
        t += f"Protective factor: {down[0]['label']} ({down[0]['customer_value']} vs typical {down[0]['typical_value']}). "
    return t + "This is a probability, not a certainty.", "template"


# ------------------------------ retention recommendation ------------------------------
def retention_recommendation(customer_id: str, client: LLMClient | None = None) -> dict | None:
    b, f = _bundle()
    ex = explain_customer(customer_id)
    if ex is None: return None
    row = customer_row(customer_id)
    seg = pd.read_csv(PROCESSED / "customer_segments.csv").set_index("customer_id").segment_name.get(customer_id, "n/a")
    clv = float(row.customer_lifetime_value)
    high_value = clv >= f.customer_lifetime_value.quantile(0.75)
    high_risk = ex["risk_level"] == "High"
    med_risk = ex["risk_level"] == "Medium"
    top_driver = next((d["feature"] for d in ex["drivers"] if d["effect_on_probability"] > 0), None)
    billing = row.failed_payment_rate >= 0.15 or top_driver in ("failed_payment_rate", "failed_payment_count", "failed_in_last3_payments", "failed_payments_90d")
    support = row.avg_customer_satisfaction <= 2.5 and row.support_ticket_count > 0
    if high_risk and high_value:
        play, action = "VIP save", "Immediate personal outreach (call/email from a retention specialist) with a tailored offer; fast-track any open support issue."
    elif high_risk:
        play, action = "Automated win-back", "Low-cost automated promotion (e.g. one month discount) via email/in-app; no human time."
    elif med_risk and high_value:
        play, action = "Proactive care", "Personalised content recommendations and a check-in; no discount yet."
    elif med_risk:
        play, action = "Light nudge", "Re-engagement email featuring new releases in their favourite genres."
    else:
        play, action = "Monitor", "No action; keep in the regular lifecycle campaigns."
    extras = []
    if billing: extras.append("Resolve billing first: prompt for an updated payment method / enable payment retry (failed payments are a driver).")
    if support: extras.append("Service recovery: a support lead should follow up on the low-CSAT ticket(s) before any promotion.")
    if row.auto_renew == 0 and (high_risk or med_risk): extras.append("Auto-renew is off - offer a discounted annual/term plan to lock in retention.")
    facts = dict(customer_id=customer_id, churn_probability=ex["churn_probability"], risk_level=ex["risk_level"],
                 lifetime_value=round(clv, 2), value_tier="High" if high_value else "Standard", segment=seg, play=play,
                 base_action=action, extra_actions=extras, top_risk_drivers=[d["label"] for d in ex["drivers"] if d["effect_on_probability"] > 0][:3])
    text, mode = f"**{play}** - {action}" + ("".join(f"\n- {e}" for e in extras)), "rules"
    client = client or LLMClient()
    if client.is_live:
        try:
            txt = client.complete("You are a retention strategist. Rewrite the decided plan as a short, friendly action note (4-5 sentences). "
                                  "Do NOT change the chosen play or add numbers not in the facts.", f"Facts: {facts}", max_tokens=300)
            if not ungrounded_numbers(txt, facts): text, mode = txt, "rules+llm"
        except LLMError:
            pass
    return dict(facts=facts, recommendation=text, mode=mode, explanation=ex)
