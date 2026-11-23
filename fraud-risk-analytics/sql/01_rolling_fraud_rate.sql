-- 01_rolling_fraud_rate.sql
-- Query 1: 3-hour rolling fraud rate by Behavioural Risk Segment.
-- RANGE on the integer hour_index means "this hour and the two before it" even when a segment has
-- an hour with no transactions (ROWS would silently stretch the window over more than 3 hours).
WITH segment_hour AS (
    SELECT risk_segment,
           hour_index,
           COUNT(*) AS txn_count,
           SUM(is_fraud) AS fraud_count,
           SUM(CASE WHEN is_fraud = 1 THEN amount ELSE 0 END) AS fraud_amount
    FROM fraud_txn
    GROUP BY risk_segment, hour_index
)
SELECT risk_segment,
       hour_index,
       hour_index % 24 AS hour_of_day,
       txn_count,
       fraud_count,
       ROUND(fraud_count::numeric / txn_count, 6) AS hourly_fraud_rate,
       SUM(txn_count) OVER w3 AS txn_3h,
       SUM(fraud_count) OVER w3 AS fraud_3h,
       -- Weighted rolling rate: total frauds / total transactions in the window
       ROUND((SUM(fraud_count) OVER w3)::numeric
             / NULLIF(SUM(txn_count) OVER w3, 0), 6) AS rolling_3h_fraud_rate,
       -- Simple average of hourly rates (shown for comparison only)
       ROUND(AVG(fraud_count::numeric / txn_count) OVER w3, 6) AS rolling_3h_avg_of_rates,
       SUM(fraud_amount) OVER w3 AS fraud_loss_3h
FROM segment_hour
WINDOW w3 AS (
    PARTITION BY risk_segment
    ORDER BY hour_index
    RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
)
ORDER BY risk_segment, hour_index;

-- ---------------------------------------------------------------------------------------------
-- Follow-up: for each segment, the single hour with the highest rolling_3h_fraud_rate
-- where txn_3h >= 100 (avoids tiny-sample noise).
-- ---------------------------------------------------------------------------------------------
WITH segment_hour AS (
    SELECT risk_segment,
           hour_index,
           COUNT(*) AS txn_count,
           SUM(is_fraud) AS fraud_count,
           SUM(CASE WHEN is_fraud = 1 THEN amount ELSE 0 END) AS fraud_amount
    FROM fraud_txn
    GROUP BY risk_segment, hour_index
),
q1 AS (
    SELECT risk_segment,
           hour_index,
           hour_index % 24 AS hour_of_day,
           SUM(txn_count) OVER w3 AS txn_3h,
           SUM(fraud_count) OVER w3 AS fraud_3h,
           ROUND((SUM(fraud_count) OVER w3)::numeric
                 / NULLIF(SUM(txn_count) OVER w3, 0), 6) AS rolling_3h_fraud_rate
    FROM segment_hour
    WINDOW w3 AS (PARTITION BY risk_segment ORDER BY hour_index
                  RANGE BETWEEN 2 PRECEDING AND CURRENT ROW)
),
ranked AS (
    SELECT q1.*,
           ROW_NUMBER() OVER (PARTITION BY risk_segment
                              ORDER BY rolling_3h_fraud_rate DESC, txn_3h DESC) AS rn
    FROM q1
    WHERE txn_3h >= 100
)
SELECT risk_segment, hour_index, hour_of_day, txn_3h, fraud_3h, rolling_3h_fraud_rate
FROM ranked
WHERE rn = 1
ORDER BY rolling_3h_fraud_rate DESC;
