"""
Deterministic 'text-to-SQL' used when no LLM is configured.  It is NOT an LLM: it maps the question onto
(a) the 37 tested business queries, or (b) a small  <metric> by <dimension>  grammar.
Everything it emits still goes through the same validation layer as LLM-generated SQL.
"""
from __future__ import annotations
import re
from database import sql_builder as sb
from src.database import db

DIALECT = "sqlite" if db.IS_SQLITE else "pg"

# keyword regex -> existing tested question id
NAMED = [
    (r"overall churn|churn rate overall|what is the churn rate\??$", 3),
    (r"retention.*channel|channel.*retention", 25),
    (r"top 10.*(title|watch)|most.watched", 6),
    (r"failed payment.*month|month.*failed payment", 8),
    (r"resolution time", 9),
    (r"csat|satisfaction.*distribution", 10),
    (r"auto.?renew", 14),
    (r"more than 3 (support )?tickets|many tickets", 15),
    (r"cohort", 20),
    (r"monthly churn", 24),
    (r"quartile|lifetime spend", 26),
    (r"at.risk revenue", 31),
    (r"win.?back", 33),
    (r"migration|upgrader|downgrader", 34),
    (r"wau|mau|stickiness", 35),
    (r"health score", 37),
    (r"country scorecard|churn.*country.*(clv|lifetime)", 30),
    (r"moving average.*(registration|signup)|signups? .*moving", 18),
    (r"decline.*(three|3).*month|three consecutive", 23),
    (r"price change", 29),
]

METRICS = {   # name -> (select expr, from/joins builder key, label)
    "customers": ("COUNT(*)", "cust", "customers"),
    "churn rate": ("ROUND(100.0 * AVG(CASE WHEN l.churned THEN 1.0 ELSE 0 END), 2)", "cust", "churn_rate_pct"),
    "churned": ("SUM(CASE WHEN l.churned THEN 1 ELSE 0 END)", "cust", "churned_customers"),
    "revenue": ("ROUND(SUM(p.amount), 2)", "pay", "revenue"),
    "failed payments": ("COUNT(*)", "failpay", "failed_payments"),
    "watch minutes": ("SUM(v.watch_duration_minutes)", "view", "total_watch_minutes"),
    "avg completion": ("ROUND(AVG(v.completion_percentage), 1)", "view", "avg_completion_pct"),
    "tickets": ("COUNT(*)", "tick", "tickets"),
    "avg csat": ("ROUND(AVG(t.customer_satisfaction_score), 2)", "tick", "avg_csat"),
    "avg resolution": ("ROUND(AVG(t.resolution_time_hours), 1)", "tick", "avg_resolution_hours"),
    "high risk": ("COUNT(*)", "risk", "high_risk_customers"),
}
FROMS = {
    "cust": "customers c JOIN churn_labels l ON l.customer_id = c.customer_id",
    "pay": "payments p JOIN customers c ON c.customer_id = p.customer_id WHERE p.payment_status = 'Success'",
    "failpay": "payments p JOIN customers c ON c.customer_id = p.customer_id WHERE p.payment_status = 'Failed'",
    "view": "viewing_activity v JOIN customers c ON c.customer_id = v.customer_id JOIN content ct ON ct.content_id = v.content_id",
    "tick": "support_tickets t JOIN customers c ON c.customer_id = t.customer_id",
    "risk": "ml_churn_scores r JOIN customers c ON c.customer_id = r.customer_id WHERE r.risk_band = 'High'",
}
DIMS = {   # name -> (expression per source key)
    "country": "c.country", "channel": "c.acquisition_channel", "acquisition": "c.acquisition_channel",
    "segment": "c.customer_segment", "gender": "c.gender", "language": "c.preferred_language",
    "device": "v.device_type", "genre": "ct.genre", "content type": "ct.content_type",
    "category": "t.issue_category", "subcategory": "t.issue_subcategory",
    "payment method": "p.payment_method", "reason": "l.churn_reason",
}
SYN = {"churn rate": ["churn rate", "churn %", "churning"], "churned": ["churned customers", "how many churned", "number of churned"],
       "customers": ["customers", "users", "subscribers", "signups"], "revenue": ["revenue", "sales", "income"],
       "failed payments": ["failed payment", "payment failure", "payments failed"], "watch minutes": ["watch time", "watch minutes", "viewing minutes", "minutes watched"],
       "avg completion": ["completion"], "tickets": ["tickets", "complaints", "support volume"],
       "avg csat": ["csat", "satisfaction"], "avg resolution": ["resolution"], "high risk": ["high risk customers", "high-risk customers", "high risk", "high-risk", "at risk customers"]}


def _pick(q: str, table: dict[str, list[str]] | dict[str, str], aliases: dict | None = None):
    """metric whose alias is the LONGEST match in the question (so 'high risk customers' beats 'customers')."""
    best, best_len = None, 0
    for k in table:
        for a in (aliases or {}).get(k, [k]):
            if a in q and len(a) > best_len: best, best_len = k, len(a)
    return best


def offline_sql(question: str) -> tuple[str, str] | None:
    q = question.lower().strip()
    for pat, qid in NAMED:
        if re.search(pat, q):
            return sb.render(next(x[4] for x in sb.Q if x[0] == qid), DIALECT), f"Matched tested business query Q{qid:02d}"
    # top N countries by churn
    m = re.search(r"top (\d+) countr\w* by churn", q)
    if m:
        return sb.render(next(x[4] for x in sb.Q if x[0] == 21).replace("churn_rank <= 5", f"churn_rank <= {int(m.group(1))}"), DIALECT), "Q21 with custom N"
    metric = _pick(q, METRICS, SYN)
    if metric is None and re.search(r"how many .*customers|number of customers", q): metric = "customers"
    dim = None
    for k in sorted(DIMS, key=len, reverse=True):
        if re.search(rf"\b{k}s?\b", q): dim = k; break
    if "by plan" in q or " plan" in q and metric in ("customers", "revenue", "churn rate", "churned"):
        dim = "plan"
    if metric and (dim or re.search(r"\btotal\b|overall|how many", q)):
        sel, src, label = METRICS[metric]
        frm = FROMS[src]
        if dim == "plan":
            if src == "pay":
                frm = ("payments p JOIN subscriptions s ON s.subscription_id = p.subscription_id "
                       "JOIN subscription_plans sp ON sp.monthly_price = s.monthly_price WHERE p.payment_status = 'Success'")
            elif src in ("cust",):
                frm = ("customers c JOIN churn_labels l ON l.customer_id = c.customer_id JOIN subscriptions s ON s.customer_id = c.customer_id "
                       "JOIN subscription_plans sp ON sp.monthly_price = s.monthly_price "
                       "WHERE s.subscription_start_date = (SELECT MAX(s2.subscription_start_date) FROM subscriptions s2 WHERE s2.customer_id = c.customer_id)")
            dim_expr = "sp.plan_name"
        elif dim:
            if dim in ("device", "genre", "content type") and src != "view": return None
            if dim in ("category", "subcategory") and src != "tick": return None
            if dim == "payment method" and src not in ("pay", "failpay"): return None
            if dim == "reason" and src != "cust": return None
            dim_expr = DIMS[dim]
            if src == "risk" and dim == "segment":            # ML segments, not the account-type column
                frm = frm.replace("WHERE", "JOIN ml_customer_segments ms ON ms.customer_id = c.customer_id WHERE"); dim_expr = "ms.segment_name"
        else:
            return f"SELECT {sel} AS {label} FROM {frm}", f"{metric} (overall)"
        order = f"ORDER BY {label} DESC"
        sql = f"SELECT {dim_expr} AS {(dim or 'plan').replace(' ', '_')}, {sel} AS {label} FROM {frm} GROUP BY {dim_expr} {order}"
        if src == "risk" and "WHERE" in frm: pass
        mm = re.search(r"top (\d+)", q)
        if mm: sql += f" LIMIT {int(mm.group(1))}"
        return sql, f"{metric} by {dim or 'plan'} (grammar template)"
    return None
