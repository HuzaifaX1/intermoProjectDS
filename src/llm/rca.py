"""
Capability 5 - Root-cause analysis agent.

Fixed investigation plan (each step = one logged SQL query; evidence is a number returned by that query):
  1. churn delta for the region (month vs previous month, vs all-region average)
  2. engagement change (viewers, minutes per viewer) for the region's customers
  3. payment-failure change
  4. support volume / CSAT / top complaint change
  5. plan-mix of churners vs base
  6. churn-reason mix
The narrative may only use numbers that were returned (grounding check); otherwise a deterministic template is used.
If churn did NOT increase, the agent says so instead of inventing a cause.
"""
from __future__ import annotations
import re
import pandas as pd
from database import sql_builder as sb
from src.database import db
from src.llm.llm_client import LLMClient, LLMError
from src.llm.grounding import ungrounded_numbers
from src.llm.reports import anchor_date

D = "sqlite" if db.IS_SQLITE else "pg"


def _q(steps: list, name: str, sql: str) -> pd.DataFrame:
    sql = sb.render(sql, D)
    df = db.read_df(sql)
    steps.append(dict(step=name, sql=sql.strip(), rows=len(df)))
    return df


def countries() -> list[str]:
    return db.read_df("SELECT DISTINCT country FROM customers ORDER BY 1").country.tolist()


def investigate(country: str, month: str | None = None, client: LLMClient | None = None) -> dict:
    if country not in countries(): raise ValueError(f"unknown country {country!r}")
    month = month or anchor_date().strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-\d{2}", month): raise ValueError("month must be YYYY-MM")
    m0 = pd.Timestamp(month + "-01"); m_prev = m0 - pd.DateOffset(months=1)
    a, b = m_prev.strftime("%Y-%m-%d"), m0.strftime("%Y-%m-%d"); c = (m0 + pd.DateOffset(months=1)).strftime("%Y-%m-%d")
    steps: list = []
    cty = f"c.country = '{country}'"

    # 1 churn
    ch = _q(steps, "1. churn rate this vs previous month", f"""
        SELECT x.mon, SUM(x.active_start) AS active_start, SUM(x.churned) AS churned FROM (
          SELECT '{month}' AS mon, CASE WHEN c.registration_date < '{b}' AND (NOT l.churned OR l.churn_date >= '{b}') THEN 1 ELSE 0 END AS active_start,
                 CASE WHEN l.churned AND l.churn_date >= '{b}' AND l.churn_date < '{c}' THEN 1 ELSE 0 END AS churned
          FROM customers c JOIN churn_labels l ON l.customer_id=c.customer_id WHERE {cty}
          UNION ALL
          SELECT 'prev', CASE WHEN c.registration_date < '{a}' AND (NOT l.churned OR l.churn_date >= '{a}') THEN 1 ELSE 0 END,
                 CASE WHEN l.churned AND l.churn_date >= '{a}' AND l.churn_date < '{b}' THEN 1 ELSE 0 END
          FROM customers c JOIN churn_labels l ON l.customer_id=c.customer_id WHERE {cty}) x GROUP BY x.mon""").set_index("mon")
    allr = _q(steps, "1b. all-region benchmark", f"""
        SELECT SUM(CASE WHEN c.registration_date < '{b}' AND (NOT l.churned OR l.churn_date >= '{b}') THEN 1 ELSE 0 END) AS active_start,
               SUM(CASE WHEN l.churned AND l.churn_date >= '{b}' AND l.churn_date < '{c}' THEN 1 ELSE 0 END) AS churned
        FROM customers c JOIN churn_labels l ON l.customer_id=c.customer_id""").iloc[0]
    def rate(r): return round(100 * r.churned / r.active_start, 2) if r.active_start else 0.0
    cur_r, prev_r = rate(ch.loc[month]), rate(ch.loc["prev"])
    facts = dict(country=country, month=month, churned_this_month=int(ch.loc[month].churned), churned_prev_month=int(ch.loc["prev"].churned),
                 churn_rate_this_month_pct=cur_r, churn_rate_prev_month_pct=prev_r, churn_rate_change_pts=round(cur_r - prev_r, 2),
                 all_regions_churn_rate_pct=round(100 * allr.churned / allr.active_start, 2), active_at_start=int(ch.loc[month].active_start))

    # 2 engagement
    eng = _q(steps, "2. engagement (viewers, minutes/viewer)", f"""
        SELECT strftime_m AS mon, COUNT(DISTINCT v.customer_id) AS viewers, SUM(v.watch_duration_minutes) AS minutes
        FROM (SELECT v.*, @YM(v.viewing_date) AS strftime_m FROM viewing_activity v) v JOIN customers c ON c.customer_id=v.customer_id
        WHERE {cty} AND v.viewing_date >= '{a}' AND v.viewing_date < '{c}' GROUP BY strftime_m""").set_index("mon")
    def mpv(k): return round(eng.loc[k].minutes / eng.loc[k].viewers, 1) if k in eng.index and eng.loc[k].viewers else None
    facts.update(viewers_this_month=int(eng.loc[month].viewers) if month in eng.index else 0,
                 viewers_prev_month=int(eng.loc[m_prev.strftime("%Y-%m")].viewers) if m_prev.strftime("%Y-%m") in eng.index else 0,
                 minutes_per_viewer_this_month=mpv(month), minutes_per_viewer_prev_month=mpv(m_prev.strftime("%Y-%m")))

    # 3 payments
    pay = _q(steps, "3. failed-payment rate", f"""
        SELECT @YM(p.payment_date) AS mon, COUNT(*) AS attempts, SUM(CASE WHEN p.payment_status='Failed' THEN 1 ELSE 0 END) AS failed
        FROM payments p JOIN customers c ON c.customer_id=p.customer_id
        WHERE {cty} AND p.payment_date >= '{a}' AND p.payment_date < '{c}' GROUP BY @YM(p.payment_date)""").set_index("mon")
    def fr(k): return round(100 * pay.loc[k].failed / pay.loc[k].attempts, 2) if k in pay.index and pay.loc[k].attempts else None
    facts.update(failed_payment_rate_this_month_pct=fr(month), failed_payment_rate_prev_month_pct=fr(m_prev.strftime("%Y-%m")))

    # 4 support
    tk = _q(steps, "4. support volume & CSAT", f"""
        SELECT @YM(t.ticket_date) AS mon, COUNT(*) AS tickets, AVG(t.customer_satisfaction_score) AS csat
        FROM support_tickets t JOIN customers c ON c.customer_id=t.customer_id
        WHERE {cty} AND t.ticket_date >= '{a}' AND t.ticket_date < '{c}' GROUP BY @YM(t.ticket_date)""").set_index("mon")
    def tv(k, col): return (round(float(tk.loc[k][col]), 2) if k in tk.index and pd.notna(tk.loc[k][col]) else None)
    facts.update(tickets_this_month=int(tv(month, "tickets") or 0), tickets_prev_month=int(tv(m_prev.strftime("%Y-%m"), "tickets") or 0),
                 csat_this_month=tv(month, "csat"), csat_prev_month=tv(m_prev.strftime("%Y-%m"), "csat"))
    top = _q(steps, "4b. top complaint this month", f"""
        SELECT t.issue_subcategory AS complaint, COUNT(*) AS n FROM support_tickets t JOIN customers c ON c.customer_id=t.customer_id
        WHERE {cty} AND t.ticket_date >= '{b}' AND t.ticket_date < '{c}' GROUP BY t.issue_subcategory ORDER BY n DESC LIMIT 1""")
    facts["top_complaint_this_month"] = (f"{top.complaint.iat[0]} ({int(top.n.iat[0])} tickets)" if len(top) else "none")

    # 5 plan mix of churners vs base
    mix = _q(steps, "5. plan mix of churners vs base", f"""
        SELECT sp.plan_name AS plan, COUNT(*) AS base,
               SUM(CASE WHEN l.churned AND l.churn_date >= '{b}' AND l.churn_date < '{c}' THEN 1 ELSE 0 END) AS churned_in_month
        FROM customers c JOIN churn_labels l ON l.customer_id=c.customer_id
        JOIN (SELECT customer_id, monthly_price, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY subscription_start_date DESC) rn FROM subscriptions) u ON u.customer_id=c.customer_id AND u.rn=1
        JOIN subscription_plans sp ON sp.monthly_price=u.monthly_price WHERE {cty} GROUP BY sp.plan_name""")
    tot_b, tot_c = mix.base.sum(), mix.churned_in_month.sum()
    facts["plan_mix"] = {r.plan: dict(share_of_base_pct=float(round(100 * r.base / tot_b, 1)),
                                      share_of_churners_pct=float(round(100 * r.churned_in_month / tot_c, 1)) if tot_c else 0.0) for r in mix.itertuples()}

    # 6 reasons
    rs = _q(steps, "6. churn reasons this month", f"""
        SELECT l.churn_reason AS reason, COUNT(*) AS n FROM churn_labels l JOIN customers c ON c.customer_id=l.customer_id
        WHERE {cty} AND l.churned AND l.churn_date >= '{b}' AND l.churn_date < '{c}' GROUP BY l.churn_reason ORDER BY n DESC LIMIT 3""")
    facts["top_churn_reasons"] = {r.reason: int(r.n) for r in rs.itertuples()}

    # ---- deterministic evidence assessment ----
    ev = []
    inc = facts["churn_rate_change_pts"]
    small = facts["churned_this_month"] < 15
    if inc <= 0.2: ev.append(f"Churn did not meaningfully increase in {country} (change {inc} pts).")
    else: ev.append(f"Churn rose from {prev_r}% to {cur_r}% in {country} ({inc} pts).")
    if facts["viewers_prev_month"] and facts["viewers_this_month"] < facts["viewers_prev_month"] * 0.93:
        ev.append(f"Engagement fell: active viewers {facts['viewers_prev_month']} -> {facts['viewers_this_month']}.")
    if facts["minutes_per_viewer_prev_month"] and facts["minutes_per_viewer_this_month"] and facts["minutes_per_viewer_this_month"] < facts["minutes_per_viewer_prev_month"] * 0.93:
        ev.append(f"Minutes per viewer fell: {facts['minutes_per_viewer_prev_month']} -> {facts['minutes_per_viewer_this_month']}.")
    if None not in (facts["failed_payment_rate_this_month_pct"], facts["failed_payment_rate_prev_month_pct"]) and \
            facts["failed_payment_rate_this_month_pct"] > facts["failed_payment_rate_prev_month_pct"] + 1.0:
        ev.append(f"Failed-payment rate rose: {facts['failed_payment_rate_prev_month_pct']}% -> {facts['failed_payment_rate_this_month_pct']}%.")
    if facts["tickets_prev_month"] and facts["tickets_this_month"] > facts["tickets_prev_month"] * 1.15:
        ev.append(f"Support volume rose: {facts['tickets_prev_month']} -> {facts['tickets_this_month']} tickets.")
    for p, v in facts["plan_mix"].items():
        if v["share_of_churners_pct"] > v["share_of_base_pct"] + 8: ev.append(f"{p} plan over-represented among churners ({v['share_of_churners_pct']}% vs {v['share_of_base_pct']}% of base).")
    if small: ev.append(f"Caution: only {facts['churned_this_month']} churn events - month-to-month moves can be noise.")
    facts["evidence"] = ev

    client = client or LLMClient(); mode, text = "template", None
    if client.is_live:
        try:
            t = client.complete("You are a data analyst doing root-cause analysis. Using ONLY the facts and evidence JSON, explain in <=150 words what the data does and does not support "
                                "about the change in churn. Do not state any number that is not in the JSON. Do not claim causation you cannot support.", f"{facts}", max_tokens=400)
            if not ungrounded_numbers(t, facts): text, mode = t, "llm"
        except LLMError:
            pass
    if text is None:
        text = " ".join(ev) + (f" The most common churn reasons were: {', '.join(f'{k} ({v})' for k, v in facts['top_churn_reasons'].items())}." if facts["top_churn_reasons"] else "")
    return dict(facts=facts, explanation=text, mode=mode, steps=steps)
