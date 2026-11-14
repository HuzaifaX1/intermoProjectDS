"""
Single source of truth for the 37 SQL business questions.

Queries are written once with a few dialect macros (@M, @ADDD, ...) and rendered to
  - database/sql_business_questions.sql         (PostgreSQL  -> the deliverable)
  - an in-memory SQLite version used by tests/run_sql_questions.py to actually execute them.

Dataset 'today' (snapshot) = 2026-06-30 (last viewing date).
"""
from __future__ import annotations
import re

ASOF = "2026-06-30"


def _split_args(s: str) -> list[str]:
    out, depth, cur, q = [], 0, "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q: q = None
            continue
        if ch in "'\"": q = ch; cur += ch; continue
        if ch == "(": depth += 1
        if ch == ")": depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out


MACROS = {
    "pg": {
        "ASOF":  lambda: f"DATE '{ASOF}'",
        "M":     lambda c: f"DATE_TRUNC('month', {c})::date",
        "WEEK":  lambda c: f"DATE_TRUNC('week', {c})::date",
        "YM":    lambda c: f"TO_CHAR({c}, 'YYYY-MM')",
        "YEAR":  lambda c: f"EXTRACT(YEAR FROM {c})::int",
        "ADDD":  lambda c, n: f"({c} + ({n}))",
        "ADDM":  lambda c, n: f"({c} + INTERVAL '{n} month')::date",
        "DIFFD": lambda a, b: f"({a} - {b})",
        "R":     lambda e, n: f"ROUND(CAST({e} AS NUMERIC), {n})",
    },
    "sqlite": {
        "ASOF":  lambda: f"'{ASOF}'",
        "M":     lambda c: f"date({c}, 'start of month')",
        "WEEK":  lambda c: f"date({c}, '-6 days', 'weekday 1')",
        "YM":    lambda c: f"strftime('%Y-%m', {c})",
        "YEAR":  lambda c: f"CAST(strftime('%Y', {c}) AS INTEGER)",
        "ADDD":  lambda c, n: f"date({c}, '{int(eval(n)):+d} day')",
        "ADDM":  lambda c, n: f"date({c}, '{int(n):+d} month')",
        "DIFFD": lambda a, b: f"CAST(julianday({a}) - julianday({b}) AS INTEGER)",
        "R":     lambda e, n: f"ROUND(CAST({e} AS NUMERIC), {n})",
    },
}


def render(sql: str, dialect: str) -> str:
    pat = re.compile(r"@([A-Z]+)\(")
    while True:
        m = pat.search(sql)
        if not m:
            break
        name, i = m.group(1), m.end()
        depth, j = 1, i
        while depth:
            depth += {"(": 1, ")": -1}.get(sql[j], 0)
            j += 1
        args = _split_args(sql[i:j - 1])
        args = [render(a, dialect) for a in args]
        sql = sql[:m.start()] + MACROS[dialect][name](*args) + sql[j:]
    return sql.replace("@ASOF", MACROS[dialect]["ASOF"]())


# --------------------------------------------------------------------------- #
# Shared CTE: each customer's CURRENT subscription (latest segment)
# --------------------------------------------------------------------------- #
CUR_SUB = """cur_sub AS (
    SELECT customer_id, plan_id, monthly_price, auto_renew,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY subscription_start_date DESC) AS rn
    FROM subscriptions
)"""

# Q: (id, tier, title, business_question, sql)
Q: list[tuple] = []


def add(n, tier, title, text, sql):
    Q.append((n, tier, title, text, sql.strip()))


# ============================ SECTION A — INTERMEDIATE ============================
add(1, "A", "Active customers by country",
    "How many active customers does the platform currently have, by country?", """
SELECT c.country, COUNT(*) AS active_customers
FROM customers c
JOIN churn_labels l ON l.customer_id = c.customer_id
WHERE l.churned = FALSE
GROUP BY c.country
ORDER BY active_customers DESC;""")

add(2, "A", "Revenue by plan",
    "Total and average monthly revenue by subscription plan (successful payments only).", """
-- NOTE: the plan is derived from the price actually charged (sp.monthly_price = s.monthly_price)
-- because 570 'Plan Changed' segments carry the NEW plan's price on the OLD plan_id (see README, data caveats).
WITH monthly AS (
    SELECT sp.plan_name, @M(p.payment_date) AS pay_month, SUM(p.amount) AS revenue
    FROM payments p
    JOIN subscriptions s       ON s.subscription_id = p.subscription_id
    JOIN subscription_plans sp ON sp.monthly_price  = s.monthly_price
    WHERE p.payment_status = 'Success'
    GROUP BY sp.plan_name, @M(p.payment_date)
)
SELECT plan_name,
       @R(SUM(revenue), 2) AS total_revenue,
       @R(AVG(revenue), 2) AS avg_monthly_revenue,
       COUNT(*)            AS months_with_revenue
FROM monthly
GROUP BY plan_name
ORDER BY total_revenue DESC;""")

add(3, "A", "Overall churn rate", "What is the overall churn rate?", """
SELECT COUNT(*) AS customers,
       SUM(CASE WHEN churned THEN 1 ELSE 0 END) AS churned_customers,
       @R(100.0 * SUM(CASE WHEN churned THEN 1 ELSE 0 END) / COUNT(*), 2) AS churn_rate_pct
FROM churn_labels;""")

add(4, "A", "Acquisition channel volume & churn",
    "Which acquisition channel brought in the most customers, and what is each channel's churn rate?", """
SELECT c.acquisition_channel,
       COUNT(*) AS customers,
       SUM(CASE WHEN l.churned THEN 1 ELSE 0 END) AS churned,
       @R(100.0 * SUM(CASE WHEN l.churned THEN 1 ELSE 0 END) / COUNT(*), 2) AS churn_rate_pct
FROM customers c
JOIN churn_labels l ON l.customer_id = c.customer_id
GROUP BY c.acquisition_channel
ORDER BY customers DESC;""")

add(5, "A", "Average age by plan", "What is the average customer age by subscription plan (current plan)?", f"""
WITH {CUR_SUB}
SELECT sp.plan_name, COUNT(*) AS customers, @R(AVG(c.age), 1) AS avg_age
FROM cur_sub cs
JOIN customers c           ON c.customer_id = cs.customer_id
JOIN subscription_plans sp ON sp.monthly_price = cs.monthly_price
WHERE cs.rn = 1
GROUP BY sp.plan_name
ORDER BY sp.plan_name;""")

add(6, "A", "Top 10 most-watched titles", "Top 10 titles by total watch minutes.", """
SELECT ct.title, ct.content_type, ct.genre, SUM(v.watch_duration_minutes) AS total_watch_minutes
FROM viewing_activity v
JOIN content ct ON ct.content_id = v.content_id
GROUP BY ct.content_id, ct.title, ct.content_type, ct.genre
ORDER BY total_watch_minutes DESC
LIMIT 10;""")

add(7, "A", "Completion % by content type & genre",
    "Average completion_percentage by content_type and genre.", """
SELECT ct.content_type, ct.genre, @R(AVG(v.completion_percentage), 1) AS avg_completion_pct, COUNT(*) AS sessions
FROM viewing_activity v
JOIN content ct ON ct.content_id = v.content_id
GROUP BY ct.content_type, ct.genre
ORDER BY ct.content_type, avg_completion_pct DESC;""")

add(8, "A", "Failed payments by month (last 12 months)",
    "How many failed payments occurred in each of the last 12 months?", """
-- The payments table ends 2026-05-31, so the 12-month window is anchored on the last payment date (not the viewing snapshot).
SELECT @YM(payment_date) AS pay_month, COUNT(*) AS failed_payments
FROM payments
WHERE payment_status = 'Failed'
  AND payment_date >  @ADDM((SELECT MAX(payment_date) FROM payments), -12)
GROUP BY @YM(payment_date)
ORDER BY pay_month;""")

add(9, "A", "Resolution time by issue category",
    "Average resolution_time_hours by issue_category.", """
SELECT issue_category, COUNT(*) AS resolved_tickets, @R(AVG(resolution_time_hours), 1) AS avg_resolution_hours
FROM support_tickets
WHERE resolution_time_hours IS NOT NULL
GROUP BY issue_category
ORDER BY avg_resolution_hours DESC;""")

add(10, "A", "CSAT distribution", "Distribution of customer_satisfaction_score over resolved/closed tickets.", """
SELECT customer_satisfaction_score AS csat, COUNT(*) AS tickets,
       @R(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_scored
FROM support_tickets
WHERE ticket_status IN ('Resolved', 'Closed') AND customer_satisfaction_score IS NOT NULL
GROUP BY customer_satisfaction_score
ORDER BY csat;""")

add(11, "A", "Viewing minutes by device", "Which device_type generates the most total viewing minutes?", """
SELECT device_type, SUM(watch_duration_minutes) AS total_minutes,
       @R(100.0 * SUM(watch_duration_minutes) / SUM(SUM(watch_duration_minutes)) OVER (), 1) AS pct_of_total
FROM viewing_activity
GROUP BY device_type
ORDER BY total_minutes DESC;""")

add(12, "A", "Avg rating by sentiment label", "Average rating from customer_feedback grouped by sentiment_label.", """
-- Also shows the label noise: 'Positive' rows with low ratings / 'Negative' rows with high ratings.
SELECT sentiment_label, COUNT(*) AS reviews, @R(AVG(rating), 2) AS avg_rating,
       MIN(rating) AS min_rating, MAX(rating) AS max_rating
FROM customer_feedback
GROUP BY sentiment_label
ORDER BY avg_rating DESC;""")

add(13, "A", "Signups by channel and year", "How many customers signed up through each channel in each calendar year?", """
SELECT @YEAR(registration_date) AS signup_year, acquisition_channel, COUNT(*) AS signups
FROM customers
GROUP BY @YEAR(registration_date), acquisition_channel
ORDER BY signup_year, signups DESC;""")

add(14, "A", "Auto-renew off %", "What percentage of customers have auto_renew turned off (current subscription)?", f"""
WITH {CUR_SUB}
SELECT COUNT(*) AS customers,
       SUM(CASE WHEN auto_renew THEN 0 ELSE 1 END) AS auto_renew_off,
       @R(100.0 * SUM(CASE WHEN auto_renew THEN 0 ELSE 1 END) / COUNT(*), 2) AS pct_auto_renew_off
FROM cur_sub WHERE rn = 1;""")

add(15, "A", "Customers with > 3 tickets", "List all customers with more than 3 support tickets.", """
SELECT customer_id, COUNT(*) AS ticket_count
FROM support_tickets
GROUP BY customer_id
HAVING COUNT(*) > 3
ORDER BY ticket_count DESC, customer_id;""")

# ============================ SECTION B — ADVANCED ============================
add(16, "B", "RANK plans by active-subscription revenue",
    "RANK() plans by monthly_price x count of active subscriptions.", """
SELECT sp.plan_name, COUNT(*) AS active_subscriptions, sp.monthly_price,
       @R(sp.monthly_price * COUNT(*), 2) AS monthly_recurring_revenue,
       RANK() OVER (ORDER BY sp.monthly_price * COUNT(*) DESC) AS revenue_rank
FROM subscriptions s
JOIN subscription_plans sp ON sp.plan_id = s.plan_id
WHERE s.subscription_status = 'Active'
GROUP BY sp.plan_id, sp.plan_name, sp.monthly_price
ORDER BY revenue_rank;""")

add(17, "B", "Most recent ticket per customer", "ROW_NUMBER() to return each customer's most recent support ticket.", """
WITH ranked AS (
    SELECT t.*, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY ticket_date DESC, ticket_id DESC) AS rn
    FROM support_tickets t
    WHERE ticket_date IS NOT NULL          -- malformed dates were nulled during cleaning
)
SELECT customer_id, ticket_id, ticket_date, issue_category, issue_subcategory, ticket_status, customer_satisfaction_score
FROM ranked
WHERE rn = 1
ORDER BY ticket_date DESC
LIMIT 100;""")

add(18, "B", "3-month moving average of signups", "3-month moving average of new registrations.", """
WITH monthly AS (
    SELECT @M(registration_date) AS reg_month, COUNT(*) AS new_customers
    FROM customers GROUP BY @M(registration_date)
)
SELECT reg_month, new_customers,
       @R(AVG(new_customers) OVER (ORDER BY reg_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 1) AS moving_avg_3m
FROM monthly
ORDER BY reg_month;""")

add(19, "B", "Month-over-month watch-time decline (LAG)",
    "Customers whose watch time in the most recent month is lower than the prior month.", """
WITH monthly AS (
    SELECT customer_id, @M(viewing_date) AS vmonth, SUM(watch_duration_minutes) AS minutes
    FROM viewing_activity GROUP BY customer_id, @M(viewing_date)
), lagged AS (
    SELECT customer_id, vmonth, minutes,
           LAG(minutes) OVER (PARTITION BY customer_id ORDER BY vmonth) AS prev_minutes,
           LAG(vmonth)  OVER (PARTITION BY customer_id ORDER BY vmonth) AS prev_month,
           MAX(vmonth)  OVER (PARTITION BY customer_id) AS last_month
    FROM monthly
)
SELECT customer_id, prev_month, prev_minutes, vmonth AS latest_month, minutes AS latest_minutes,
       @R(100.0 * (minutes - prev_minutes) / prev_minutes, 1) AS pct_change
FROM lagged
WHERE vmonth = last_month AND vmonth = DATE_PLACEHOLDER AND prev_minutes IS NOT NULL AND minutes < prev_minutes
ORDER BY pct_change
LIMIT 100;""".replace("DATE_PLACEHOLDER", "@M(@ASOF)"))

add(20, "B", "Registration cohort retention (1/3/6 months)",
    "Cohort retention: % of each registration-month cohort still active 1, 3 and 6 months later.", """
-- A customer is 'still active at +N months' if they have not churned on/before registration + N months.
-- Only cohorts old enough to be observed at +N months (reg + N months <= snapshot) are counted for that column.
WITH base AS (
    SELECT c.customer_id, @M(c.registration_date) AS cohort_month, c.registration_date,
           l.churned, l.churn_date
    FROM customers c JOIN churn_labels l ON l.customer_id = c.customer_id
), flags AS (
    SELECT cohort_month,
           CASE WHEN @ADDM(registration_date, 1) <= @ASOF THEN 1 ELSE 0 END AS obs1,
           CASE WHEN @ADDM(registration_date, 3) <= @ASOF THEN 1 ELSE 0 END AS obs3,
           CASE WHEN @ADDM(registration_date, 6) <= @ASOF THEN 1 ELSE 0 END AS obs6,
           CASE WHEN NOT churned OR churn_date > @ADDM(registration_date, 1) THEN 1 ELSE 0 END AS act1,
           CASE WHEN NOT churned OR churn_date > @ADDM(registration_date, 3) THEN 1 ELSE 0 END AS act3,
           CASE WHEN NOT churned OR churn_date > @ADDM(registration_date, 6) THEN 1 ELSE 0 END AS act6
    FROM base
)
SELECT cohort_month, COUNT(*) AS cohort_size,
       @R(100.0 * SUM(act1 * obs1) / NULLIF(SUM(obs1), 0), 1) AS retained_1m_pct,
       @R(100.0 * SUM(act3 * obs3) / NULLIF(SUM(obs3), 0), 1) AS retained_3m_pct,
       @R(100.0 * SUM(act6 * obs6) / NULLIF(SUM(obs6), 0), 1) AS retained_6m_pct
FROM flags
GROUP BY cohort_month
ORDER BY cohort_month DESC
LIMIT 36;""")

add(21, "B", "Top-5 countries by churn rate (DENSE_RANK)", "DENSE_RANK() countries by churn rate; top 5.", """
WITH country_churn AS (
    SELECT c.country, COUNT(*) AS customers,
           100.0 * SUM(CASE WHEN l.churned THEN 1 ELSE 0 END) / COUNT(*) AS churn_rate
    FROM customers c JOIN churn_labels l ON l.customer_id = c.customer_id
    GROUP BY c.country
), ranked AS (
    SELECT country, customers, churn_rate, DENSE_RANK() OVER (ORDER BY churn_rate DESC) AS churn_rank
    FROM country_churn
)
SELECT country, customers, @R(churn_rate, 2) AS churn_rate_pct, churn_rank
FROM ranked WHERE churn_rank <= 5 ORDER BY churn_rank, country;""")

add(22, "B", "Running total of payments per customer", "Running total of successful payments per customer.", """
SELECT customer_id, payment_date, amount,
       @R(SUM(amount) OVER (PARTITION BY customer_id ORDER BY payment_date, payment_id
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_total
FROM payments
WHERE payment_status = 'Success'
ORDER BY customer_id, payment_date
LIMIT 200;""")

add(23, "B", "Three consecutive months of declining watch time",
    "Customers whose watch time fell for three consecutive months (N < N-1 < N-2).", """
WITH monthly AS (
    SELECT customer_id, @M(viewing_date) AS vmonth, SUM(watch_duration_minutes) AS minutes
    FROM viewing_activity GROUP BY customer_id, @M(viewing_date)
), seq AS (
    SELECT customer_id, vmonth, minutes,
           LAG(minutes, 1) OVER w AS m1, LAG(minutes, 2) OVER w AS m2,
           LAG(vmonth, 2)  OVER w AS month_n2
    FROM monthly
    WINDOW w AS (PARTITION BY customer_id ORDER BY vmonth)
)
SELECT customer_id, month_n2 AS first_month, vmonth AS last_month,
       m2 AS minutes_n2, m1 AS minutes_n1, minutes AS minutes_n
FROM seq
WHERE m2 IS NOT NULL AND minutes < m1 AND m1 < m2
  AND vmonth = @M(@ASOF)                    -- decline is current (ending in the latest month)
ORDER BY (m2 - minutes) DESC
LIMIT 100;""")

add(24, "B", "Monthly churn rate (12 months)", "Churned in month X / active at the start of month X.", """
-- Months come from a generated calendar; churn dates in the data start Oct-2025, earlier months are 0 by construction.
WITH RECURSIVE months(m) AS (
    SELECT @M(@ADDM(@ASOF, -11))
    UNION ALL
    SELECT @ADDM(m, 1) FROM months WHERE m < @M(@ASOF)
)
SELECT @YM(mo.m) AS month,
       SUM(CASE WHEN c.registration_date < mo.m AND (NOT l.churned OR l.churn_date >= mo.m) THEN 1 ELSE 0 END) AS active_at_start,
       SUM(CASE WHEN l.churned AND @M(l.churn_date) = mo.m THEN 1 ELSE 0 END) AS churned_in_month,
       @R(100.0 * SUM(CASE WHEN l.churned AND @M(l.churn_date) = mo.m THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN c.registration_date < mo.m AND (NOT l.churned OR l.churn_date >= mo.m) THEN 1 ELSE 0 END), 0), 2) AS monthly_churn_rate_pct
FROM months mo
CROSS JOIN customers c
JOIN churn_labels l ON l.customer_id = c.customer_id
GROUP BY mo.m
ORDER BY mo.m;""".replace("@ADDM(m, 1) FROM", "@ADDM(m, 1) FROM"))

add(25, "B", "Retention by acquisition channel", "% of customers acquired per channel still active today.", """
SELECT c.acquisition_channel, COUNT(*) AS acquired,
       SUM(CASE WHEN l.churned THEN 0 ELSE 1 END) AS still_active,
       @R(100.0 * SUM(CASE WHEN l.churned THEN 0 ELSE 1 END) / COUNT(*), 2) AS retention_rate_pct
FROM customers c JOIN churn_labels l ON l.customer_id = c.customer_id
GROUP BY c.acquisition_channel
ORDER BY retention_rate_pct DESC;""")

add(26, "B", "Lifetime spend quartiles (NTILE)", "Total lifetime spend per customer; NTILE(4) quartiles.", """
WITH spend AS (
    SELECT c.customer_id, COALESCE(SUM(CASE WHEN p.payment_status = 'Success' THEN p.amount END), 0) AS lifetime_spend
    FROM customers c LEFT JOIN payments p ON p.customer_id = c.customer_id
    GROUP BY c.customer_id
), q AS (
    SELECT customer_id, lifetime_spend, NTILE(4) OVER (ORDER BY lifetime_spend DESC) AS spend_quartile
    FROM spend
)
SELECT spend_quartile, COUNT(*) AS customers, @R(MIN(lifetime_spend), 2) AS min_spend,
       @R(AVG(lifetime_spend), 2) AS avg_spend, @R(MAX(lifetime_spend), 2) AS max_spend,
       @R(SUM(lifetime_spend), 2) AS total_spend
FROM q GROUP BY spend_quartile ORDER BY spend_quartile;""")

add(27, "B", "Top-3 ticket subcategories per country", "Top 3 issue_subcategory by volume per country (CTE + ROW_NUMBER).", """
WITH vol AS (
    SELECT c.country, t.issue_subcategory, COUNT(*) AS tickets
    FROM support_tickets t JOIN customers c ON c.customer_id = t.customer_id
    GROUP BY c.country, t.issue_subcategory
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY country ORDER BY tickets DESC, issue_subcategory) AS rn FROM vol
)
SELECT country, rn AS rank_in_country, issue_subcategory, tickets
FROM ranked WHERE rn <= 3 ORDER BY country, rn;""")

# ============================ SECTION C — EXPERT ============================
# Shared composite "risk" CTE (also used by Q28, Q31). Higher = riskier. All components 0..1.
RISK_CTE = """last_view AS (
    SELECT customer_id, MAX(viewing_date) AS last_view_date FROM viewing_activity GROUP BY customer_id
), pay AS (
    SELECT customer_id,
           SUM(CASE WHEN payment_status = 'Failed' THEN 1 ELSE 0 END) AS failed_payments,
           COUNT(*) AS payment_attempts
    FROM payments GROUP BY customer_id
), tix AS (
    SELECT customer_id, COUNT(*) AS ticket_count FROM support_tickets GROUP BY customer_id
), raw_risk AS (
    SELECT c.customer_id,
           COALESCE(@DIFFD(@ASOF, lv.last_view_date), 365)                  AS days_since_last_activity,
           COALESCE(1.0 * p.failed_payments / NULLIF(p.payment_attempts, 0), 0) AS failed_payment_rate,
           COALESCE(t.ticket_count, 0)                                      AS support_ticket_count
    FROM customers c
    LEFT JOIN last_view lv ON lv.customer_id = c.customer_id
    LEFT JOIN pay p        ON p.customer_id  = c.customer_id
    LEFT JOIN tix t        ON t.customer_id  = c.customer_id
), scored AS (
    SELECT customer_id, days_since_last_activity, failed_payment_rate, support_ticket_count,
           -- min-max normalisation of each signal, equal-ish weights (recency 0.5, payments 0.3, support 0.2)
           ( 0.5 * (days_since_last_activity * 1.0 / NULLIF(MAX(days_since_last_activity) OVER (), 0))
           + 0.3 * (failed_payment_rate / NULLIF(MAX(failed_payment_rate) OVER (), 0))
           + 0.2 * (support_ticket_count * 1.0 / NULLIF(MAX(support_ticket_count) OVER (), 0)) ) AS risk_score
    FROM raw_risk
)"""

add(28, "C", "2+ failed payments in 90 days AND high churn risk",
    "Active customers with 2+ failed payments in the last 90 days who are also flagged high churn risk.", f"""
-- Last 90 days = the 90 days up to the last payment date in the data (2026-05-31).
-- 'High risk' here = top quartile of the composite SQL risk score (same score as Q31).
-- Once the ML model has been run, replace the risk filter with:  ml.churn_probability >= 0.5
WITH {RISK_CTE.replace('scored AS (', 'scored AS (')},
risk_q AS (
    SELECT s.*, NTILE(4) OVER (ORDER BY risk_score DESC) AS risk_quartile FROM scored s
), recent_fail AS (
    SELECT customer_id, COUNT(*) AS failed_payment_count
    FROM payments
    WHERE payment_status = 'Failed' AND payment_date > @ADDD((SELECT MAX(payment_date) FROM payments), -90)
    GROUP BY customer_id HAVING COUNT(*) >= 2
), {CUR_SUB}
SELECT rf.customer_id, rf.failed_payment_count, sp.plan_name AS current_plan, @R(rq.risk_score, 3) AS risk_score
FROM recent_fail rf
JOIN risk_q rq ON rq.customer_id = rf.customer_id AND rq.risk_quartile = 1
JOIN cur_sub cs ON cs.customer_id = rf.customer_id AND cs.rn = 1
JOIN subscription_plans sp ON sp.monthly_price = cs.monthly_price
JOIN churn_labels l ON l.customer_id = rf.customer_id AND l.churned = FALSE
ORDER BY rf.failed_payment_count DESC, rq.risk_score DESC;""")

add(29, "C", "Engagement 30d before vs after the latest price change",
    "Avg watch minutes/session in the 30 days before vs after each customer's most recent price change.", """
-- A 'price change' = consecutive subscription segments whose plan-catalogue price differs (upgrade/downgrade).
-- (subscriptions.monthly_price cannot be used: on 'Plan Changed' rows it already holds the NEW price - see README.)
-- The change date is the start date of the later segment. Viewing data only covers 2025-07..2026-06,
-- so only changes with viewing on at least one side of the change produce a result.
WITH seg AS (
    SELECT s.customer_id, s.subscription_start_date AS change_date, sp.monthly_price,
           LAG(sp.monthly_price) OVER (PARTITION BY s.customer_id ORDER BY s.subscription_start_date) AS prev_price
    FROM subscriptions s JOIN subscription_plans sp ON sp.plan_id = s.plan_id
), changes AS (
    SELECT customer_id, change_date, prev_price, monthly_price
    FROM seg WHERE prev_price IS NOT NULL AND prev_price <> monthly_price
), latest AS (
    -- most recent change per customer
    SELECT customer_id, change_date, prev_price, monthly_price,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY change_date DESC) AS r FROM changes
), eng AS (
    SELECT l.customer_id, l.change_date, l.prev_price, l.monthly_price,
           AVG(CASE WHEN v.viewing_date >= @ADDD(l.change_date, -30) AND v.viewing_date <  l.change_date THEN v.watch_duration_minutes END) AS before_avg,
           AVG(CASE WHEN v.viewing_date >= l.change_date AND v.viewing_date <= @ADDD(l.change_date, 30) THEN v.watch_duration_minutes END) AS after_avg
    FROM latest l LEFT JOIN viewing_activity v ON v.customer_id = l.customer_id
    WHERE l.r = 1
    GROUP BY l.customer_id, l.change_date, l.prev_price, l.monthly_price
)
SELECT customer_id, change_date, prev_price, monthly_price AS new_price,
       @R(before_avg, 1) AS avg_min_before, @R(after_avg, 1) AS avg_min_after,
       @R(100.0 * (after_avg - before_avg) / NULLIF(before_avg, 0), 1) AS pct_change
FROM eng
WHERE before_avg IS NOT NULL AND after_avg IS NOT NULL
ORDER BY change_date DESC
LIMIT 200;""")

add(30, "C", "Country scorecard (customers, churn, CLV, top reason)",
    "Per country: customers, churned, churn rate, avg CLV of churned customers and the top churn_reason.", """
WITH clv AS (
    SELECT customer_id, SUM(CASE WHEN payment_status = 'Success' THEN amount ELSE 0 END) AS clv
    FROM payments GROUP BY customer_id
), base AS (
    SELECT c.country, l.churned, l.churn_reason, COALESCE(v.clv, 0) AS clv
    FROM customers c
    JOIN churn_labels l ON l.customer_id = c.customer_id
    LEFT JOIN clv v ON v.customer_id = c.customer_id
), agg AS (
    SELECT country, COUNT(*) AS total_customers,
           SUM(CASE WHEN churned THEN 1 ELSE 0 END) AS churned_customers,
           AVG(CASE WHEN churned THEN clv END) AS avg_clv_churned
    FROM base GROUP BY country
), reasons AS (
    SELECT country, churn_reason, COUNT(*) AS n,
           ROW_NUMBER() OVER (PARTITION BY country ORDER BY COUNT(*) DESC, churn_reason) AS rn
    FROM base WHERE churned GROUP BY country, churn_reason
)
SELECT a.country, a.total_customers, a.churned_customers,
       @R(100.0 * a.churned_customers / a.total_customers, 2) AS churn_rate_pct,
       @R(a.avg_clv_churned, 2) AS avg_clv_of_churned, r.churn_reason AS top_churn_reason
FROM agg a LEFT JOIN reasons r ON r.country = a.country AND r.rn = 1
ORDER BY churn_rate_pct DESC;""")

add(31, "C", "At-risk revenue report (top 50)",
    "Composite SQL risk score x monthly_price for active customers; top 50 at-risk revenue.", f"""
WITH {RISK_CTE}, {CUR_SUB}
SELECT s.customer_id, sp.plan_name, cs.monthly_price, s.days_since_last_activity,
       @R(s.failed_payment_rate, 3) AS failed_payment_rate, s.support_ticket_count,
       @R(s.risk_score, 3) AS risk_score,
       @R(s.risk_score * cs.monthly_price, 3) AS at_risk_revenue
FROM scored s
JOIN churn_labels l ON l.customer_id = s.customer_id AND l.churned = FALSE
JOIN cur_sub cs     ON cs.customer_id = s.customer_id AND cs.rn = 1
JOIN subscription_plans sp ON sp.monthly_price = cs.monthly_price
ORDER BY at_risk_revenue DESC
LIMIT 50;""")

add(32, "C", "Top-5 complaints per country, last completed quarter",
    "Top 5 issue_subcategory per country for the most recent completed quarter, with avg resolution time and CSAT.", """
-- Snapshot = 2026-06-30 is a quarter-end, so the most recent completed quarter is 2026-Q2 (2026-04-01 .. 2026-06-30).
WITH q AS (
    SELECT c.country, t.issue_subcategory, COUNT(*) AS tickets,
           AVG(t.resolution_time_hours) AS avg_resolution_hours,
           AVG(t.customer_satisfaction_score) AS avg_csat
    FROM support_tickets t JOIN customers c ON c.customer_id = t.customer_id
    WHERE t.ticket_date >= DATE_Q_START AND t.ticket_date <= @ASOF
    GROUP BY c.country, t.issue_subcategory
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY country ORDER BY tickets DESC, issue_subcategory) AS rn FROM q
)
SELECT country, rn AS rank_in_country, issue_subcategory, tickets,
       @R(avg_resolution_hours, 1) AS avg_resolution_hours, @R(avg_csat, 2) AS avg_csat
FROM ranked WHERE rn <= 5 ORDER BY country, rn;""".replace("DATE_Q_START", "@ADDD(@ASOF, -90)"))

add(33, "C", "Win-back candidates (top-quartile CLV churners)",
    "Churned customers whose pre-churn CLV was in the top quartile of churners; with churn reason and last engagement level.", """
WITH churners AS (
    SELECT l.customer_id, l.churn_date, l.churn_reason FROM churn_labels l WHERE l.churned
), clv AS (
    SELECT ch.customer_id, ch.churn_date, ch.churn_reason,
           COALESCE(SUM(CASE WHEN p.payment_status = 'Success' AND p.payment_date <= ch.churn_date THEN p.amount END), 0) AS clv_before_churn
    FROM churners ch LEFT JOIN payments p ON p.customer_id = ch.customer_id
    GROUP BY ch.customer_id, ch.churn_date, ch.churn_reason
), q AS (
    SELECT *, NTILE(4) OVER (ORDER BY clv_before_churn DESC) AS clv_quartile FROM clv
), eng AS (
    SELECT q.customer_id,
           COUNT(v.viewing_id) AS sessions_90d_before_churn,
           COALESCE(SUM(v.watch_duration_minutes), 0) AS minutes_90d_before_churn
    FROM q LEFT JOIN viewing_activity v
      ON v.customer_id = q.customer_id AND v.viewing_date <= q.churn_date AND v.viewing_date > @ADDD(q.churn_date, -90)
    WHERE q.clv_quartile = 1
    GROUP BY q.customer_id
)
SELECT q.customer_id, q.churn_date, q.churn_reason, @R(q.clv_before_churn, 2) AS clv_before_churn,
       e.sessions_90d_before_churn, e.minutes_90d_before_churn,
       CASE WHEN e.minutes_90d_before_churn >= 600 THEN 'High'
            WHEN e.minutes_90d_before_churn >= 200 THEN 'Medium' ELSE 'Low' END AS last_engagement_level
FROM q JOIN eng e ON e.customer_id = q.customer_id
ORDER BY q.clv_before_churn DESC
LIMIT 200;""")

add(34, "C", "Plan migration paths & churn by direction",
    "Most common plan-migration paths, and whether upgraders churn differently from downgraders.", """
-- Direction is judged on the plan catalogue price of the old/new plan_id (PLAN01 < PLAN02 < PLAN03).
WITH seq AS (
    SELECT s.customer_id, s.plan_id,
           LEAD(s.plan_id) OVER (PARTITION BY s.customer_id ORDER BY s.subscription_start_date) AS next_plan,
           ROW_NUMBER()    OVER (PARTITION BY s.customer_id ORDER BY s.subscription_start_date) AS seg_no
    FROM subscriptions s
), mig AS (
    SELECT m.customer_id, p1.plan_name AS from_plan, p2.plan_name AS to_plan,
           CASE WHEN p2.monthly_price > p1.monthly_price THEN 'Upgrade'
                WHEN p2.monthly_price < p1.monthly_price THEN 'Downgrade' ELSE 'Same plan (re-subscribed)' END AS direction
    FROM seq m
    JOIN subscription_plans p1 ON p1.plan_id = m.plan_id
    JOIN subscription_plans p2 ON p2.plan_id = m.next_plan
    WHERE m.next_plan IS NOT NULL
)
SELECT mg.from_plan || ' -> ' || mg.to_plan AS migration_path, mg.direction, COUNT(*) AS customers,
       SUM(CASE WHEN l.churned THEN 1 ELSE 0 END) AS churned,
       @R(100.0 * SUM(CASE WHEN l.churned THEN 1 ELSE 0 END) / COUNT(*), 2) AS churn_rate_pct,
       RANK() OVER (ORDER BY COUNT(*) DESC) AS popularity_rank
FROM mig mg JOIN churn_labels l ON l.customer_id = mg.customer_id
GROUP BY mg.from_plan, mg.to_plan, mg.direction
ORDER BY customers DESC;""")

add(35, "C", "WAU / MAU stickiness (last 6 months)",
    "Weekly and monthly active users over the last 6 months, plus the WAU/MAU stickiness ratio.", """
WITH months AS (
    SELECT @M(viewing_date) AS vmonth, COUNT(DISTINCT customer_id) AS mau
    FROM viewing_activity WHERE viewing_date > @ADDM(@M(@ASOF), -6) GROUP BY @M(viewing_date)
), weeks AS (
    SELECT @WEEK(viewing_date) AS vweek, @M(viewing_date) AS vmonth, COUNT(DISTINCT customer_id) AS wau
    FROM viewing_activity WHERE viewing_date > @ADDM(@M(@ASOF), -6) GROUP BY @WEEK(viewing_date), @M(viewing_date)
), wavg AS (
    SELECT vmonth, AVG(wau) AS avg_wau FROM weeks GROUP BY vmonth
)
SELECT @YM(m.vmonth) AS month, m.mau, @R(w.avg_wau, 0) AS avg_wau,
       @R(100.0 * w.avg_wau / m.mau, 1) AS stickiness_pct
FROM months m JOIN wavg w ON w.vmonth = m.vmonth
ORDER BY m.vmonth;""")

add(36, "C", "Proactive-outreach list: negative feedback near a failure",
    "Customers with negative feedback within 14 days of a failed payment or a CSAT <= 2 ticket.", """
-- Uses the VALIDATED sentiment (derived from the star rating) because ~5% of the raw labels are wrong.
WITH neg AS (
    SELECT feedback_id, customer_id, feedback_date FROM customer_feedback WHERE sentiment_validated = 'Negative'
), events AS (
    SELECT customer_id, payment_date AS event_date, 'Failed payment' AS event_type
    FROM payments WHERE payment_status = 'Failed'
    UNION ALL
    SELECT customer_id, ticket_date, 'Low-CSAT ticket'
    FROM support_tickets WHERE customer_satisfaction_score <= 2 AND ticket_date IS NOT NULL
)
SELECT n.customer_id, COUNT(DISTINCT n.feedback_id) AS negative_feedbacks,
       COUNT(DISTINCT e.event_type) AS distinct_event_types, MAX(n.feedback_date) AS latest_negative_feedback,
       MIN(e.event_type) AS example_event
FROM neg n
JOIN events e ON e.customer_id = n.customer_id
             AND ABS(@DIFFD(n.feedback_date, e.event_date)) <= 14
JOIN churn_labels l ON l.customer_id = n.customer_id AND l.churned = FALSE
GROUP BY n.customer_id
ORDER BY negative_feedbacks DESC, distinct_event_types DESC, n.customer_id
LIMIT 200;""")

add(37, "C", "Customer health score (0-100)",
    "Composite 0-100 health score from recency, payment failures, CSAT, tenure and plan; ranked by risk.", f"""
-- health = 30% recency + 25% payment reliability + 20% CSAT + 15% tenure + 10% plan tier.   risk = 100 - health.
WITH {CUR_SUB}, lv AS (
    SELECT customer_id, MAX(viewing_date) AS last_view FROM viewing_activity GROUP BY customer_id
), pay AS (
    SELECT customer_id, 1.0 * SUM(CASE WHEN payment_status = 'Failed' THEN 1 ELSE 0 END) / COUNT(*) AS fail_rate
    FROM payments GROUP BY customer_id
), cs AS (
    SELECT customer_id, AVG(customer_satisfaction_score) AS avg_csat FROM support_tickets
    WHERE customer_satisfaction_score IS NOT NULL GROUP BY customer_id
), comp AS (
    SELECT c.customer_id, sp.plan_name,
           COALESCE(@DIFFD(@ASOF, lv.last_view), 365) AS days_since_view,
           COALESCE(pay.fail_rate, 0)                  AS fail_rate,
           COALESCE(cs.avg_csat, 3.5)                  AS avg_csat,          -- neutral-ish prior when no tickets
           @DIFFD(@ASOF, c.registration_date)          AS tenure_days,
           CASE sp.plan_name WHEN 'Premium' THEN 1.0 WHEN 'Standard' THEN 0.6 ELSE 0.3 END AS plan_score
    FROM customers c
    JOIN cur_sub u ON u.customer_id = c.customer_id AND u.rn = 1
    JOIN subscription_plans sp ON sp.monthly_price = u.monthly_price
    LEFT JOIN lv  ON lv.customer_id  = c.customer_id
    LEFT JOIN pay ON pay.customer_id = c.customer_id
    LEFT JOIN cs  ON cs.customer_id  = c.customer_id
), norm AS (
    SELECT customer_id, plan_name, days_since_view, fail_rate, avg_csat, tenure_days,
           1.0 - MIN(days_since_view, 90) / 90.0                         AS s_recency,    -- 0 days => 1, >=90 days => 0
           1.0 - MIN(fail_rate / 0.25, 1.0)                              AS s_payment,    -- >=25% failures => 0
           (avg_csat - 1.0) / 4.0                                        AS s_csat,
           MIN(tenure_days / 1095.0, 1.0)                                AS s_tenure,     -- 3 years => 1
           plan_score
    FROM comp
)
SELECT customer_id, plan_name, days_since_view, @R(fail_rate, 3) AS fail_rate, @R(avg_csat, 2) AS avg_csat, tenure_days,
       @R(100 * (0.30 * s_recency + 0.25 * s_payment + 0.20 * s_csat + 0.15 * s_tenure + 0.10 * plan_score), 1) AS health_score,
       @R(100 - 100 * (0.30 * s_recency + 0.25 * s_payment + 0.20 * s_csat + 0.15 * s_tenure + 0.10 * plan_score), 1) AS risk_score
FROM norm
ORDER BY risk_score DESC
LIMIT 200;""")


def write_postgres_file(path: str) -> None:
    head = f"""-- ============================================================================
-- Netflix Customer Intelligence & AI Analytics Copilot
-- 37 SQL business questions  (PostgreSQL dialect)
-- Dataset snapshot ("today") = {ASOF}
-- Auto-generated by database/sql_builder.py  -- edit the builder, not this file.
-- ============================================================================
"""
    tiers = {"A": "SECTION A - INTERMEDIATE", "B": "SECTION B - ADVANCED", "C": "SECTION C - EXPERT"}
    out, cur = [head], None
    for n, tier, title, text, sql in Q:
        if tier != cur:
            out.append(f"\n-- {'=' * 70}\n-- {tiers[tier]}\n-- {'=' * 70}\n"); cur = tier
        sql_pg = render(sql, "pg").replace("MIN(days_since_view, 90)", "LEAST(days_since_view, 90)") \
                                  .replace("MIN(fail_rate / 0.25, 1.0)", "LEAST(fail_rate / 0.25, 1.0)") \
                                  .replace("MIN(tenure_days / 1095.0, 1.0)", "LEAST(tenure_days / 1095.0, 1.0)") \
                                  .replace("WITH RECURSIVE", "WITH RECURSIVE")
        out.append(f"-- Q{n:02d}. {title}\n-- {text}\n{sql_pg}\n")
    open(path, "w").write("\n".join(out))


def sqlite_query(n: int) -> str:
    sql = next(q[4] for q in Q if q[0] == n)
    return render(sql, "sqlite")
