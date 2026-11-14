"""
Capability 4 - Automated business report generator.

Facts are computed by SQL (read-only).  The report keeps CALCULATED FACTS and AI INTERPRETATION in
separate, labelled sections; the narrative is rejected if it contains numbers that are not in the facts.

Reporting anchor = the last date for which ALL sources have data (payments end 2026-05-31 while viewing
runs to 2026-06-30), so no metric is silently computed on a partial period.
"""
from __future__ import annotations
import datetime as dt
import pandas as pd
from database import sql_builder as sb
from src.database import db
from src.llm.llm_client import LLMClient, LLMError
from src.llm.grounding import ungrounded_numbers

D = "sqlite" if db.IS_SQLITE else "pg"


def q(sql: str) -> pd.DataFrame:
    return db.read_df(sb.render(sql, D))


def anchor_date() -> pd.Timestamp:
    pay = q("SELECT MAX(payment_date) AS d FROM payments").d.iat[0]
    view = q("SELECT MAX(viewing_date) AS d FROM viewing_activity").d.iat[0]
    return min(pd.Timestamp(pay), pd.Timestamp(view))


def periods(kind: str):
    a = anchor_date()
    if kind == "weekly":
        end = a; start = end - pd.Timedelta(days=6); n = 7
    elif kind == "monthly":
        start = a.replace(day=1); end = a; n = (end - start).days + 1
    elif kind == "quarterly":
        start = (a - pd.DateOffset(months=3) + pd.Timedelta(days=1)).normalize(); end = a; n = (end - start).days + 1
    else:
        raise ValueError(kind)
    pend = start - pd.Timedelta(days=1)
    pstart = pend.replace(day=1) if kind == "monthly" else start - pd.Timedelta(days=n)   # monthly: previous CALENDAR month
    return (start, end), (pstart, pend)


def _metrics(s: pd.Timestamp, e: pd.Timestamp) -> dict:
    s_, e_ = s.date().isoformat(), e.date().isoformat()
    pay = q(f"""SELECT COALESCE(SUM(CASE WHEN payment_status='Success' THEN amount END),0) AS revenue,
                SUM(CASE WHEN payment_status='Failed' THEN 1 ELSE 0 END) AS failed, COUNT(*) AS attempts
                FROM payments WHERE payment_date BETWEEN '{s_}' AND '{e_}'""").iloc[0]
    new = q(f"SELECT COUNT(*) AS n FROM customers WHERE registration_date BETWEEN '{s_}' AND '{e_}'").n.iat[0]
    ch = q(f"""SELECT SUM(CASE WHEN l.churned AND l.churn_date BETWEEN '{s_}' AND '{e_}' THEN 1 ELSE 0 END) AS churned,
               SUM(CASE WHEN c.registration_date < '{s_}' AND (NOT l.churned OR l.churn_date >= '{s_}') THEN 1 ELSE 0 END) AS active_start
               FROM customers c JOIN churn_labels l ON l.customer_id=c.customer_id""").iloc[0]
    eng = q(f"""SELECT COUNT(DISTINCT customer_id) AS viewers, COALESCE(SUM(watch_duration_minutes),0) AS minutes, COUNT(*) AS sessions
                FROM viewing_activity WHERE viewing_date BETWEEN '{s_}' AND '{e_}'""").iloc[0]
    tk = q(f"""SELECT COUNT(*) AS tickets, AVG(customer_satisfaction_score) AS csat, AVG(resolution_time_hours) AS res_h
               FROM support_tickets WHERE ticket_date BETWEEN '{s_}' AND '{e_}'""").iloc[0]
    top = q(f"""SELECT issue_subcategory AS complaint, COUNT(*) AS tickets FROM support_tickets
                WHERE ticket_date BETWEEN '{s_}' AND '{e_}' GROUP BY issue_subcategory ORDER BY tickets DESC LIMIT 3""")
    m = dict(revenue=round(float(pay.revenue), 2), failed_payments=int(pay.failed),
             failed_payment_rate_pct=round(100 * pay.failed / pay.attempts, 2) if pay.attempts else 0.0,
             new_signups=int(new), churned_customers=int(ch.churned or 0), active_at_start=int(ch.active_start or 0),
             churn_rate_pct=round(100 * (ch.churned or 0) / ch.active_start, 2) if ch.active_start else 0.0,
             active_viewers=int(eng.viewers), watch_minutes=int(eng.minutes),
             minutes_per_viewer=round(eng.minutes / eng.viewers, 1) if eng.viewers else 0.0,
             tickets=int(tk.tickets), avg_csat=round(float(tk.csat), 2) if pd.notna(tk.csat) else None,
             avg_resolution_hours=round(float(tk.res_h), 1) if pd.notna(tk.res_h) else None,
             top_complaints=top.to_dict("records"))
    return m


REPORT_SYSTEM = """You are the chief-of-staff writing a weekly/monthly/quarterly business review for executives of a streaming service.
Use ONLY the numbers in the JSON facts. Never invent or estimate figures. Output markdown with exactly these headings:
## Executive summary (3 sentences) / ## Key findings (4 bullets) / ## Risks (3 bullets) / ## Recommendations (3 bullets).
Label clearly any statement that is your interpretation rather than a calculated number (e.g. 'Interpretation:')."""


def _delta(cur, prev):
    if prev in (None, 0) or cur is None: return None
    return round(100 * (cur - prev) / prev, 1)


def generate_report(kind: str = "monthly", client: LLMClient | None = None) -> dict:
    client = client or LLMClient()
    (s, e), (ps, pe) = periods(kind)
    cur, prev = _metrics(s, e), _metrics(ps, pe)
    risk = q("""SELECT COUNT(*) AS high_risk_customers, ROUND(SUM(u.monthly_price),2) AS monthly_revenue_at_risk
                FROM ml_churn_scores r JOIN churn_labels l ON l.customer_id=r.customer_id AND l.churned = FALSE
                JOIN (SELECT customer_id, monthly_price, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY subscription_start_date DESC) rn FROM subscriptions) u
                  ON u.customer_id=r.customer_id AND u.rn=1
                WHERE r.risk_band='High'""").iloc[0]
    facts = dict(period=kind, start=str(s.date()), end=str(e.date()), previous_start=str(ps.date()), previous_end=str(pe.date()),
                 current=cur, previous=prev,
                 pct_change={k: _delta(cur[k], prev[k]) for k in ["revenue", "new_signups", "churned_customers", "active_viewers", "watch_minutes", "tickets"]},
                 high_risk_customers_now=int(risk.high_risk_customers), monthly_revenue_at_risk=float(risk.monthly_revenue_at_risk))
    kinds = {"weekly": "week", "monthly": "month", "quarterly": "quarter"}
    facts_md = f"""## Calculated facts ({kinds[kind]} {facts['start']} → {facts['end']} vs previous {facts['previous_start']} → {facts['previous_end']})
| Metric | Current | Previous | Change |
|---|---:|---:|---:|
| Revenue (successful payments) | ${cur['revenue']:,.2f} | ${prev['revenue']:,.2f} | {facts['pct_change']['revenue']}% |
| New signups | {cur['new_signups']} | {prev['new_signups']} | {facts['pct_change']['new_signups']}% |
| Churned customers | {cur['churned_customers']} | {prev['churned_customers']} | {facts['pct_change']['churned_customers']}% |
| Churn rate (% of start-of-period actives) | {cur['churn_rate_pct']}% | {prev['churn_rate_pct']}% | |
| Failed-payment rate | {cur['failed_payment_rate_pct']}% | {prev['failed_payment_rate_pct']}% | |
| Active viewers | {cur['active_viewers']} | {prev['active_viewers']} | {facts['pct_change']['active_viewers']}% |
| Watch minutes per viewer | {cur['minutes_per_viewer']} | {prev['minutes_per_viewer']} | |
| Support tickets | {cur['tickets']} | {prev['tickets']} | {facts['pct_change']['tickets']}% |
| Avg CSAT | {cur['avg_csat']} | {prev['avg_csat']} | |

Top complaints this period: {', '.join(f"{c['complaint']} ({c['tickets']})" for c in cur['top_complaints']) or 'n/a'}.  
High-risk active customers today: **{facts['high_risk_customers_now']}** (≈ ${facts['monthly_revenue_at_risk']:,.2f}/month of recurring revenue).
"""
    mode, ai = "template", None
    if client.is_live:
        try:
            txt = client.complete(REPORT_SYSTEM, f"Facts JSON: {facts}", max_tokens=900)
            bad = ungrounded_numbers(txt, facts)
            if not bad: ai, mode = txt, "llm"
            else: mode = f"template (LLM output rejected: ungrounded numbers {bad[:4]})"
        except LLMError:
            pass
    if ai is None:
        ch, rv = facts["pct_change"]["churned_customers"], facts["pct_change"]["revenue"]
        ai = f"""## Executive summary
Revenue was ${cur['revenue']:,.2f} ({rv}% vs the previous period) with {cur['churned_customers']} customers churned (churn rate {cur['churn_rate_pct']}%). Engagement stood at {cur['active_viewers']} active viewers averaging {cur['minutes_per_viewer']} minutes. {facts['high_risk_customers_now']} active customers are currently flagged high-risk.

## Key findings
- Churned customers changed {ch}% vs the previous period; failed-payment rate was {cur['failed_payment_rate_pct']}% (previous {prev['failed_payment_rate_pct']}%).
- New signups: {cur['new_signups']} vs {prev['new_signups']} previously.
- Support: {cur['tickets']} tickets, average CSAT {cur['avg_csat']}.
- Largest complaint: {cur['top_complaints'][0]['complaint'] if cur['top_complaints'] else 'n/a'}.

## Risks
- Interpretation: the high-risk group (≈ ${facts['monthly_revenue_at_risk']:,.2f}/month) is the main near-term revenue exposure.
- Interpretation: failed payments cause involuntary churn and are cheaper to fix than voluntary churn.
- Interpretation: low-CSAT support experiences can precede cancellations.

## Recommendations
- Run the retention playbook on the high-risk list, prioritising high lifetime-value customers.
- Add payment-retry / card-update prompts for customers with recent failed payments.
- Review the top complaint category with the support lead and track CSAT weekly.
"""
    md = f"# {kind.capitalize()} business report — Netflix Customer Intelligence\n\n{facts_md}\n---\n# AI interpretation ({mode})\n*Narrative below is generated from the facts above; it is interpretation, not new data.*\n\n{ai}"
    return dict(markdown=md, facts=facts, mode=mode)
