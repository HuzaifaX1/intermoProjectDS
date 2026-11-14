# Data caveats & decisions (read before the interview - these show real analyst judgement)

| # | Finding | Evidence | Decision |
|---|---|---|---|
| 1 | 48 exact duplicate customers | 8,048 → 8,000 rows | dropped; `customer_id` verified unique |
| 2 | Country spelled 83 different ways (20 real countries), 409 missing | USA/US/UK/IN/... | mapped to 20 countries (raises on unmapped values); missing → customer's modal `login_location` (0 Unknown left) |
| 3 | Age: 342 missing, 21 impossible | <13 or >100 | null → median by `customer_segment` + `age_was_missing` flag |
| 4 | `state_or_region` 100% blank | | dropped |
| 5 | Viewing: 161 watch times of 500–900 min; 6,068 sessions shorter than watch time | | winsorised at Q3+3·IQR (163 min) + flag; session raised to ≥ watch time |
| 6 | Payments: 1,112 anomalous amounts (656 inflated, 250 zero, 206 prorated/discounted) | expected = subscription price | zero/inflated restored to expected price (906); prorated kept; all flagged |
| 7 | Payments had no usable subscription link | | matched to the segment covering `payment_date` (100% matched) |
| 8 | 61 malformed ticket dates | | NULL (no invented dates) + `ticket_date_valid` |
| 9 | `sentiment_label` wrong on 5.2% of reviews | label vs star rating | `sentiment_validated` derived from rating |
| 10 | **Plan-change rows carry the NEW plan's price on the OLD `plan_id`** (570 rows); payments follow the price | of 6,963 payments on those segments, 6,901 equal the segment price and 0 equal the catalogue price of `plan_id` | plan derived from price actually charged; `price_matches_plan` flag; migration analysis uses `plan_id` (documented) |
| 11 | **Behaviour continues after `churn_date`** (1,105 payments, 5,563 views) | | features computed at the snapshot; never truncate at `churn_date` (window length would leak the label) |
| 12 | Viewing sessions ≈ double in May–Jun 2026; payments end 2026-05-31; churn dates only Oct-2025 → Jun-2026 | monthly counts | reports anchored on the last date where all sources have data (2026-05-31); monthly-churn query shows 0 before Oct-2025 by construction |

## Leakage policy
Never features: `churned`, `churn_date`, `churn_reason`, `subscription_status`, `cancellation_*`, last segment end date.
Churn model also drops `customer_lifetime_value`; CLV model drops all payment-derived columns.
Scores for training rows are **out-of-fold** (honest) – the DB/app never shows in-sample predictions.
