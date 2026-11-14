# SQL business questions - executed results (SQLite build)


## Q01 [A] Active customers by country
*How many active customers does the platform currently have, by country?*

rows: **20**  |  OK 

| country        |   active_customers |
|:---------------|-------------------:|
| United States  |               1134 |
| India          |                984 |
| United Kingdom |                489 |
| Canada         |                326 |
| Brazil         |                308 |
| Germany        |                289 |
| Mexico         |                246 |
| France         |                243 |
| Japan          |                217 |
| Philippines    |                186 |


## Q02 [A] Revenue by plan
*Total and average monthly revenue by subscription plan (successful payments only).*

rows: **3**  |  OK 

| plan_name   |   total_revenue |   avg_monthly_revenue |   months_with_revenue |
|:------------|----------------:|----------------------:|----------------------:|
| Standard    |          607541 |               6826.31 |                    89 |
| Premium     |          486721 |               5468.78 |                    89 |
| Basic       |          300853 |               3380.38 |                    89 |


## Q03 [A] Overall churn rate
*What is the overall churn rate?*

rows: **1**  |  OK 

|   customers |   churned_customers |   churn_rate_pct |
|------------:|--------------------:|-----------------:|
|        8000 |                1991 |            24.89 |


## Q04 [A] Acquisition channel volume & churn
*Which acquisition channel brought in the most customers, and what is each channel's churn rate?*

rows: **8**  |  OK 

| acquisition_channel      |   customers |   churned |   churn_rate_pct |
|:-------------------------|------------:|----------:|-----------------:|
| Organic Search           |        1786 |       445 |            24.92 |
| Paid Social              |        1427 |       370 |            25.93 |
| Referral                 |        1081 |       259 |            23.96 |
| App Store                |         990 |       240 |            24.24 |
| Affiliate Partner        |         793 |       200 |            25.22 |
| Email Campaign           |         785 |       197 |            25.1  |
| Partner Bundle (Telecom) |         640 |       151 |            23.59 |
| Direct                   |         498 |       129 |            25.9  |


## Q05 [A] Average age by plan
*What is the average customer age by subscription plan (current plan)?*

rows: **3**  |  OK 

| plan_name   |   customers |   avg_age |
|:------------|------------:|----------:|
| Basic       |        3368 |      32.7 |
| Premium     |        1614 |      32.5 |
| Standard    |        3018 |      32.5 |


## Q06 [A] Top 10 most-watched titles
*Top 10 titles by total watch minutes.*

rows: **10**  |  OK 

| title                | content_type   | genre    |   total_watch_minutes |
|:---------------------|:---------------|:---------|----------------------:|
| Iron Kingdom Part 6  | TV Show        | Drama    |                  8269 |
| Distant Harbor       | Movie          | Family   |                  8126 |
| Crimson City         | TV Show        | Sports   |                  8024 |
| Golden Border        | Limited Series | Crime    |                  7993 |
| Scarlet River Part 4 | Documentary    | Crime    |                  7971 |
| Iron Empire          | TV Show        | Mystery  |                  7689 |
| Northern Storm       | TV Show        | Thriller |                  7659 |
| Golden Symphony      | Movie          | Anime    |                  7657 |
| Wild Echo            | Movie          | Crime    |                  7642 |
| Scarlet Storm        | Limited Series | Mystery  |                  7638 |


## Q07 [A] Completion % by content type & genre
*Average completion_percentage by content_type and genre.*

rows: **76**  |  OK 

| content_type   | genre       |   avg_completion_pct |   sessions |
|:---------------|:------------|---------------------:|-----------:|
| Documentary    | Sports      |                 72.6 |        140 |
| Documentary    | Action      |                 71.9 |        282 |
| Documentary    | Drama       |                 71.6 |        296 |
| Documentary    | Romance     |                 71.2 |        134 |
| Documentary    | Anime       |                 71.2 |        640 |
| Documentary    | Fantasy     |                 71   |       1104 |
| Documentary    | Mystery     |                 70.9 |        113 |
| Documentary    | Documentary |                 70.8 |        660 |
| Documentary    | Crime       |                 70.5 |        287 |
| Documentary    | Thriller    |                 70.4 |       1097 |


## Q08 [A] Failed payments by month (last 12 months)
*How many failed payments occurred in each of the last 12 months?*

rows: **12**  |  OK 

| pay_month   |   failed_payments |
|:------------|------------------:|
| 2025-06     |                95 |
| 2025-07     |                85 |
| 2025-08     |                82 |
| 2025-09     |                80 |
| 2025-10     |                98 |
| 2025-11     |                74 |
| 2025-12     |                84 |
| 2026-01     |                91 |
| 2026-02     |                66 |
| 2026-03     |                82 |


## Q09 [A] Resolution time by issue category
*Average resolution_time_hours by issue_category.*

rows: **6**  |  OK 

| issue_category     |   resolved_tickets |   avg_resolution_hours |
|:-------------------|-------------------:|-----------------------:|
| Streaming Quality  |               1000 |                   18.4 |
| Device & App       |                555 |                   18.3 |
| Content            |                337 |                   18   |
| Subscription       |                662 |                   18   |
| Account Access     |                751 |                   17.5 |
| Billing & Payments |               1287 |                   17.2 |


## Q10 [A] CSAT distribution
*Distribution of customer_satisfaction_score over resolved/closed tickets.*

rows: **5**  |  OK 

|   csat |   tickets |   pct_of_scored |
|-------:|----------:|----------------:|
|      1 |       283 |             6.2 |
|      2 |       858 |            18.7 |
|      3 |      1506 |            32.8 |
|      4 |      1279 |            27.9 |
|      5 |       666 |            14.5 |


## Q11 [A] Viewing minutes by device
*Which device_type generates the most total viewing minutes?*

rows: **6**  |  OK 

| device_type    |   total_minutes |   pct_of_total |
|:---------------|----------------:|---------------:|
| Smart TV       |         1220471 |           38.2 |
| Mobile         |          960331 |           30   |
| Laptop         |          445001 |           13.9 |
| Tablet         |          380604 |           11.9 |
| Gaming Console |          191249 |            6   |
| Unknown        |              12 |            0   |


## Q12 [A] Avg rating by sentiment label
*Average rating from customer_feedback grouped by sentiment_label.*

rows: **3**  |  OK 

| sentiment_label   |   reviews |   avg_rating |   min_rating |   max_rating |
|:------------------|----------:|-------------:|-------------:|-------------:|
| Positive          |      1978 |         4.4  |            1 |            5 |
| Neutral           |      1606 |         3.03 |            1 |            5 |
| Negative          |      1462 |         1.64 |            1 |            5 |


## Q13 [A] Signups by channel and year
*How many customers signed up through each channel in each calendar year?*

rows: **64**  |  OK 

|   signup_year | acquisition_channel      |   signups |
|--------------:|:-------------------------|----------:|
|          2019 | Organic Search           |       224 |
|          2019 | Paid Social              |       188 |
|          2019 | Referral                 |       145 |
|          2019 | App Store                |       119 |
|          2019 | Affiliate Partner        |       115 |
|          2019 | Email Campaign           |       106 |
|          2019 | Partner Bundle (Telecom) |        82 |
|          2019 | Direct                   |        69 |
|          2020 | Organic Search           |       233 |
|          2020 | Paid Social              |       191 |


## Q14 [A] Auto-renew off %
*What percentage of customers have auto_renew turned off (current subscription)?*

rows: **1**  |  OK 

|   customers |   auto_renew_off |   pct_auto_renew_off |
|------------:|-----------------:|---------------------:|
|        8000 |             1470 |                18.38 |


## Q15 [A] Customers with > 3 tickets
*List all customers with more than 3 support tickets.*

rows: **120**  |  OK 

| customer_id   |   ticket_count |
|:--------------|---------------:|
| CUST004986    |              7 |
| CUST007899    |              7 |
| CUST000057    |              6 |
| CUST000777    |              6 |
| CUST001205    |              6 |
| CUST002955    |              6 |
| CUST004588    |              6 |
| CUST006121    |              6 |
| CUST000021    |              5 |
| CUST000110    |              5 |


## Q16 [B] RANK plans by active-subscription revenue
*RANK() plans by monthly_price x count of active subscriptions.*

rows: **3**  |  OK 

| plan_name   |   active_subscriptions |   monthly_price |   monthly_recurring_revenue |   revenue_rank |
|:------------|-----------------------:|----------------:|----------------------------:|---------------:|
| Standard    |                   2276 |           15.49 |                     35255.2 |              1 |
| Premium     |                   1251 |           22.99 |                     28760.5 |              2 |
| Basic       |                   2482 |            6.99 |                     17349.2 |              3 |


## Q17 [B] Most recent ticket per customer
*ROW_NUMBER() to return each customer's most recent support ticket.*

rows: **100**  |  OK 

| customer_id   | ticket_id   | ticket_date   | issue_category     | issue_subcategory             | ticket_status   |   customer_satisfaction_score |
|:--------------|:------------|:--------------|:-------------------|:------------------------------|:----------------|------------------------------:|
| CUST000160    | TCK0000134  | 2026-06-30    | Billing & Payments | Price dispute                 | Resolved        |                             2 |
| CUST000171    | TCK0000146  | 2026-06-30    | Billing & Payments | Refund request                | Pending         |                           nan |
| CUST000758    | TCK0000593  | 2026-06-30    | Device & App       | Download failure              | Resolved        |                             3 |
| CUST001112    | TCK0000858  | 2026-06-30    | Billing & Payments | Duplicate charge              | Closed          |                             2 |
| CUST001528    | TCK0001185  | 2026-06-30    | Billing & Payments | Failed payment                | Resolved        |                             3 |
| CUST002094    | TCK0001600  | 2026-06-30    | Streaming Quality  | App crashing                  | Resolved        |                             3 |
| CUST002196    | TCK0001689  | 2026-06-30    | Billing & Payments | Duplicate charge              | Pending         |                           nan |
| CUST003396    | TCK0002652  | 2026-06-30    | Device & App       | Device not supported          | Closed          |                             3 |
| CUST003794    | TCK0002942  | 2026-06-30    | Streaming Quality  | Low resolution                | Resolved        |                             5 |
| CUST004134    | TCK0003187  | 2026-06-30    | Content            | Content unavailable in region | Closed          |                             5 |


## Q18 [B] 3-month moving average of signups
*3-month moving average of new registrations.*

rows: **89**  |  OK 

| reg_month   |   new_customers |   moving_avg_3m |
|:------------|----------------:|----------------:|
| 2019-01-01  |              91 |            91   |
| 2019-02-01  |              82 |            86.5 |
| 2019-03-01  |              86 |            86.3 |
| 2019-04-01  |              71 |            79.7 |
| 2019-05-01  |              98 |            85   |
| 2019-06-01  |              77 |            82   |
| 2019-07-01  |              90 |            88.3 |
| 2019-08-01  |              80 |            82.3 |
| 2019-09-01  |              91 |            87   |
| 2019-10-01  |              90 |            87   |


## Q19 [B] Month-over-month watch-time decline (LAG)
*Customers whose watch time in the most recent month is lower than the prior month.*

rows: **100**  |  OK 

| customer_id   | prev_month   |   prev_minutes | latest_month   |   latest_minutes |   pct_change |
|:--------------|:-------------|---------------:|:---------------|-----------------:|-------------:|
| CUST007855    | 2026-05-01   |            240 | 2026-06-01     |                3 |        -98.8 |
| CUST002800    | 2026-05-01   |            156 | 2026-06-01     |                3 |        -98.1 |
| CUST002990    | 2026-05-01   |            134 | 2026-06-01     |                3 |        -97.8 |
| CUST003815    | 2026-05-01   |            137 | 2026-06-01     |                3 |        -97.8 |
| CUST007349    | 2026-04-01   |            139 | 2026-06-01     |                3 |        -97.8 |
| CUST001883    | 2026-05-01   |            127 | 2026-06-01     |                3 |        -97.6 |
| CUST006070    | 2026-05-01   |            123 | 2026-06-01     |                3 |        -97.6 |
| CUST005408    | 2025-12-01   |            119 | 2026-06-01     |                3 |        -97.5 |
| CUST000683    | 2026-04-01   |            115 | 2026-06-01     |                3 |        -97.4 |
| CUST001941    | 2026-05-01   |            115 | 2026-06-01     |                3 |        -97.4 |


## Q20 [B] Registration cohort retention (1/3/6 months)
*Cohort retention: % of each registration-month cohort still active 1, 3 and 6 months later.*

rows: **36**  |  OK 

| cohort_month   |   cohort_size |   retained_1m_pct |   retained_3m_pct |   retained_6m_pct |
|:---------------|--------------:|------------------:|------------------:|------------------:|
| 2026-05-01     |            83 |              84   |             nan   |             nan   |
| 2026-04-01     |            79 |              88.6 |             nan   |             nan   |
| 2026-03-01     |           103 |              92.2 |              75.2 |             nan   |
| 2026-02-01     |           101 |              99   |              79.2 |             nan   |
| 2026-01-01     |            84 |              94   |              81   |             nan   |
| 2025-12-01     |            86 |              97.7 |              86   |              72.5 |
| 2025-11-01     |            81 |              98.8 |              92.6 |              77.8 |
| 2025-10-01     |           110 |             100   |              93.6 |              80.9 |
| 2025-09-01     |            88 |              98.9 |              95.5 |              86.4 |
| 2025-08-01     |            87 |             100   |              98.9 |              89.7 |


## Q21 [B] Top-5 countries by churn rate (DENSE_RANK)
*DENSE_RANK() countries by churn rate; top 5.*

rows: **5**  |  OK 

| country     |   customers |   churn_rate_pct |   churn_rank |
|:------------|------------:|-----------------:|-------------:|
| South Korea |         215 |            29.3  |            1 |
| Germany     |         401 |            27.93 |            2 |
| Indonesia   |         249 |            26.91 |            3 |
| Nigeria     |         228 |            26.75 |            4 |
| France      |         329 |            26.14 |            5 |


## Q22 [B] Running total of payments per customer
*Running total of successful payments per customer.*

rows: **200**  |  OK 

| customer_id   | payment_date   |   amount |   running_total |
|:--------------|:---------------|---------:|----------------:|
| CUST000001    | 2022-04-30     |    22.99 |           22.99 |
| CUST000001    | 2022-05-30     |    22.99 |           45.98 |
| CUST000001    | 2022-06-29     |    22.99 |           68.97 |
| CUST000001    | 2022-07-29     |    22.99 |           91.96 |
| CUST000001    | 2022-08-28     |    22.99 |          114.95 |
| CUST000001    | 2022-09-27     |    11.49 |          126.44 |
| CUST000001    | 2022-10-27     |    22.99 |          149.43 |
| CUST000001    | 2022-11-26     |    22.99 |          172.42 |
| CUST000001    | 2022-12-26     |    22.99 |          195.41 |
| CUST000001    | 2023-01-25     |    22.99 |          218.4  |


## Q23 [B] Three consecutive months of declining watch time
*Customers whose watch time fell for three consecutive months (N < N-1 < N-2).*

rows: **100**  |  OK 

| customer_id   | first_month   | last_month   |   minutes_n2 |   minutes_n1 |   minutes_n |
|:--------------|:--------------|:-------------|-------------:|-------------:|------------:|
| CUST006840    | 2026-04-01    | 2026-06-01   |          366 |           88 |           3 |
| CUST004261    | 2026-03-01    | 2026-06-01   |          350 |           46 |          20 |
| CUST006584    | 2026-04-01    | 2026-06-01   |          338 |           48 |          17 |
| CUST005350    | 2026-03-01    | 2026-06-01   |          324 |          159 |          31 |
| CUST006991    | 2026-04-01    | 2026-06-01   |          324 |          130 |          49 |
| CUST007112    | 2026-01-01    | 2026-06-01   |          226 |           34 |           7 |
| CUST005688    | 2026-04-01    | 2026-06-01   |          240 |           50 |          25 |
| CUST000533    | 2026-01-01    | 2026-06-01   |          219 |           74 |           5 |
| CUST001403    | 2026-04-01    | 2026-06-01   |          253 |          122 |          50 |
| CUST003659    | 2026-03-01    | 2026-06-01   |          236 |          172 |          38 |


## Q24 [B] Monthly churn rate (12 months)
*Churned in month X / active at the start of month X.*

rows: **12**  |  OK 

| month   |   active_at_start |   churned_in_month |   monthly_churn_rate_pct |
|:--------|------------------:|-------------------:|-------------------------:|
| 2025-07 |              7007 |                  0 |                     0    |
| 2025-08 |              7098 |                  0 |                     0    |
| 2025-09 |              7185 |                  0 |                     0    |
| 2025-10 |              7273 |                198 |                     2.72 |
| 2025-11 |              7185 |                200 |                     2.78 |
| 2025-12 |              7066 |                213 |                     3.01 |
| 2026-01 |              6939 |                253 |                     3.65 |
| 2026-02 |              6770 |                190 |                     2.81 |
| 2026-03 |              6681 |                213 |                     3.19 |
| 2026-04 |              6571 |                223 |                     3.39 |


## Q25 [B] Retention by acquisition channel
*% of customers acquired per channel still active today.*

rows: **8**  |  OK 

| acquisition_channel      |   acquired |   still_active |   retention_rate_pct |
|:-------------------------|-----------:|---------------:|---------------------:|
| Partner Bundle (Telecom) |        640 |            489 |                76.41 |
| Referral                 |       1081 |            822 |                76.04 |
| App Store                |        990 |            750 |                75.76 |
| Organic Search           |       1786 |           1341 |                75.08 |
| Email Campaign           |        785 |            588 |                74.9  |
| Affiliate Partner        |        793 |            593 |                74.78 |
| Direct                   |        498 |            369 |                74.1  |
| Paid Social              |       1427 |           1057 |                74.07 |


## Q26 [B] Lifetime spend quartiles (NTILE)
*Total lifetime spend per customer; NTILE(4) quartiles.*

rows: **4**  |  OK 

|   spend_quartile |   customers |   min_spend |   avg_spend |   max_spend |   total_spend |
|-----------------:|------------:|------------:|------------:|------------:|--------------:|
|                1 |        2000 |      232.35 |      297.72 |      344.85 |        595438 |
|                2 |        2000 |      185.88 |      216.2  |      232.35 |        432403 |
|                3 |        2000 |       97.86 |      109.76 |      185.88 |        219526 |
|                4 |        2000 |        0    |       73.87 |       97.86 |        147749 |


## Q27 [B] Top-3 ticket subcategories per country
*Top 3 issue_subcategory by volume per country (CTE + ROW_NUMBER).*

rows: **60**  |  OK 

| country   |   rank_in_country | issue_subcategory   |   tickets |
|:----------|------------------:|:--------------------|----------:|
| Argentina |                 1 | Invoice question    |        11 |
| Argentina |                 2 | Failed payment      |         9 |
| Argentina |                 3 | Low resolution      |         9 |
| Australia |                 1 | App crashing        |        14 |
| Australia |                 2 | Invoice question    |        14 |
| Australia |                 3 | Audio sync issue    |        10 |
| Brazil    |                 1 | Buffering           |        21 |
| Brazil    |                 2 | Refund request      |        19 |
| Brazil    |                 3 | Login failure       |        18 |
| Canada    |                 1 | Invoice question    |        23 |


## Q28 [C] 2+ failed payments in 90 days AND high churn risk
*Active customers with 2+ failed payments in the last 90 days who are also flagged high churn risk.*

rows: **4**  |  OK 

| customer_id   |   failed_payment_count | current_plan   |   risk_score |
|:--------------|-----------------------:|:---------------|-------------:|
| CUST002514    |                      2 | Basic          |        0.235 |
| CUST004108    |                      2 | Standard       |        0.205 |
| CUST005057    |                      2 | Premium        |        0.203 |
| CUST000439    |                      2 | Basic          |        0.199 |


## Q29 [C] Engagement 30d before vs after the latest price change
*Avg watch minutes/session in the 30 days before vs after each customer's most recent price change.*

rows: **45**  |  OK 

| customer_id   | change_date   |   prev_price |   new_price |   avg_min_before |   avg_min_after |   pct_change |
|:--------------|:--------------|-------------:|------------:|-----------------:|----------------:|-------------:|
| CUST000946    | 2026-06-14    |         6.99 |       15.49 |             45   |            57.7 |         28.1 |
| CUST005049    | 2026-06-12    |         6.99 |       22.99 |             44   |            21.5 |        -51.1 |
| CUST006659    | 2026-06-08    |         6.99 |       15.49 |             35.5 |            30.5 |        -14.1 |
| CUST003897    | 2026-05-29    |        22.99 |       15.49 |             63.5 |            27.7 |        -56.4 |
| CUST007145    | 2026-05-26    |        15.49 |        6.99 |             29.5 |            44.7 |         51.4 |
| CUST000064    | 2026-05-23    |        15.49 |        6.99 |             80   |            66   |        -17.5 |
| CUST001316    | 2026-05-20    |        22.99 |       15.49 |             49   |            45.5 |         -7.1 |
| CUST004285    | 2026-05-19    |        22.99 |       15.49 |             57   |            39.3 |        -31   |
| CUST002883    | 2026-05-07    |        15.49 |        6.99 |             36   |            65.5 |         81.9 |
| CUST002841    | 2026-05-04    |         6.99 |       15.49 |             79   |            15   |        -81   |


## Q30 [C] Country scorecard (customers, churn, CLV, top reason)
*Per country: customers, churned, churn rate, avg CLV of churned customers and the top churn_reason.*

rows: **20**  |  OK 

| country       |   total_customers |   churned_customers |   churn_rate_pct |   avg_clv_of_churned | top_churn_reason           |
|:--------------|------------------:|--------------------:|-----------------:|---------------------:|:---------------------------|
| South Korea   |               215 |                  63 |            29.3  |               171.61 | No longer needed           |
| Germany       |               401 |                 112 |            27.93 |               148.98 | Too expensive              |
| Indonesia     |               249 |                  67 |            26.91 |               140.76 | Too expensive              |
| Nigeria       |               228 |                  61 |            26.75 |               167.82 | Found alternative platform |
| France        |               329 |                  86 |            26.14 |               169.6  | Too expensive              |
| India         |              1322 |                 338 |            25.57 |               159.27 | Too expensive              |
| Japan         |               291 |                  74 |            25.43 |               175.68 | Too expensive              |
| United States |              1520 |                 386 |            25.39 |               162.06 | Too expensive              |
| Canada        |               433 |                 107 |            24.71 |               174.2  | Too expensive              |
| Philippines   |               247 |                  61 |            24.7  |               154.08 | Too expensive              |


## Q31 [C] At-risk revenue report (top 50)
*Composite SQL risk score x monthly_price for active customers; top 50 at-risk revenue.*

rows: **50**  |  OK 

| customer_id   | plan_name   |   monthly_price |   days_since_last_activity |   failed_payment_rate |   support_ticket_count |   risk_score |   at_risk_revenue |
|:--------------|:------------|----------------:|---------------------------:|----------------------:|-----------------------:|-------------:|------------------:|
| CUST003950    | Premium     |           22.99 |                        354 |                 0.133 |                      1 |        0.554 |            12.725 |
| CUST005845    | Premium     |           22.99 |                        365 |                 0.071 |                      1 |        0.55  |            12.645 |
| CUST002668    | Premium     |           22.99 |                        365 |                 0     |                      1 |        0.529 |            12.152 |
| CUST005992    | Premium     |           22.99 |                        365 |                 0     |                      1 |        0.529 |            12.152 |
| CUST006617    | Premium     |           22.99 |                        365 |                 0     |                      1 |        0.529 |            12.152 |
| CUST006781    | Premium     |           22.99 |                        365 |                 0.067 |                      0 |        0.52  |            11.955 |
| CUST004295    | Premium     |           22.99 |                        350 |                 0.133 |                      0 |        0.519 |            11.942 |
| CUST004092    | Premium     |           22.99 |                        349 |                 0.067 |                      0 |        0.498 |            11.451 |
| CUST006215    | Premium     |           22.99 |                        332 |                 0.067 |                      0 |        0.475 |            10.916 |
| CUST000801    | Premium     |           22.99 |                        286 |                 0.067 |                      2 |        0.469 |            10.781 |


## Q32 [C] Top-5 complaints per country, last completed quarter
*Top 5 issue_subcategory per country for the most recent completed quarter, with avg resolution time and CSAT.*

rows: **100**  |  OK 

| country   |   rank_in_country | issue_subcategory             |   tickets |   avg_resolution_hours |   avg_csat |
|:----------|------------------:|:------------------------------|----------:|-----------------------:|-----------:|
| Argentina |                 1 | Failed payment                |         4 |                   28.8 |       2.67 |
| Argentina |                 2 | Low resolution                |         3 |                   19.5 |       3.33 |
| Argentina |                 3 | App crashing                  |         1 |                   22.7 |       3    |
| Argentina |                 4 | Audio sync issue              |         1 |                    5.8 |       4    |
| Argentina |                 5 | Content unavailable in region |         1 |                  nan   |     nan    |
| Australia |                 1 | App crashing                  |         3 |                   25   |       4    |
| Australia |                 2 | App not loading               |         2 |                   26.3 |       4    |
| Australia |                 3 | Password reset                |         2 |                    1.2 |       3    |
| Australia |                 4 | Account locked                |         1 |                   18.5 |       2    |
| Australia |                 5 | Auto-renew complaint          |         1 |                   67.4 |       4    |


## Q33 [C] Win-back candidates (top-quartile CLV churners)
*Churned customers whose pre-churn CLV was in the top quartile of churners; with churn reason and last engagement level.*

rows: **200**  |  OK 

| customer_id   | churn_date   | churn_reason            |   clv_before_churn |   sessions_90d_before_churn |   minutes_90d_before_churn | last_engagement_level   |
|:--------------|:-------------|:------------------------|-------------------:|----------------------------:|---------------------------:|:------------------------|
| CUST000003    | 2026-04-20   | Too expensive           |             344.85 |                           1 |                          3 | Low                     |
| CUST000191    | 2026-06-28   | No longer needed        |             344.85 |                           1 |                         21 | Low                     |
| CUST000382    | 2025-11-15   | No longer needed        |             344.85 |                           2 |                        116 | Low                     |
| CUST000384    | 2026-01-04   | Not enough content      |             344.85 |                           0 |                          0 | Low                     |
| CUST000707    | 2026-05-18   | Household budget cuts   |             344.85 |                           3 |                        145 | Low                     |
| CUST000735    | 2025-12-14   | Content quality decline |             344.85 |                           2 |                         66 | Low                     |
| CUST000758    | 2026-06-02   | Technical issues        |             344.85 |                           1 |                         53 | Low                     |
| CUST000780    | 2025-11-25   | Too expensive           |             344.85 |                           0 |                          0 | Low                     |
| CUST000866    | 2026-01-26   | Too expensive           |             344.85 |                           8 |                        616 | High                    |
| CUST000976    | 2026-05-30   | Payment issues          |             344.85 |                           2 |                         56 | Low                     |


## Q34 [C] Plan migration paths & churn by direction
*Most common plan-migration paths, and whether upgraders churn differently from downgraders.*

rows: **9**  |  OK 

| migration_path       | direction                 |   customers |   churned |   churn_rate_pct |   popularity_rank |
|:---------------------|:--------------------------|------------:|----------:|-----------------:|------------------:|
| Basic -> Basic       | Same plan (re-subscribed) |         128 |        37 |            28.91 |                 1 |
| Standard -> Basic    | Downgrade                 |         119 |        31 |            26.05 |                 2 |
| Premium -> Basic     | Downgrade                 |         114 |        32 |            28.07 |                 3 |
| Standard -> Standard | Same plan (re-subscribed) |         108 |        33 |            30.56 |                 4 |
| Premium -> Standard  | Downgrade                 |         106 |        27 |            25.47 |                 5 |
| Basic -> Standard    | Upgrade                   |         101 |        30 |            29.7  |                 6 |
| Basic -> Premium     | Upgrade                   |          74 |        24 |            32.43 |                 7 |
| Premium -> Premium   | Same plan (re-subscribed) |          69 |        15 |            21.74 |                 8 |
| Standard -> Premium  | Upgrade                   |          56 |        10 |            17.86 |                 9 |


## Q35 [C] WAU / MAU stickiness (last 6 months)
*Weekly and monthly active users over the last 6 months, plus the WAU/MAU stickiness ratio.*

rows: **7**  |  OK 

| month   |   mau |   avg_wau |   stickiness_pct |
|:--------|------:|----------:|-----------------:|
| 2025-12 |  3444 |       911 |             26.5 |
| 2026-01 |  3672 |       983 |             26.8 |
| 2026-02 |  3513 |       919 |             26.1 |
| 2026-03 |  3210 |       678 |             21.1 |
| 2026-04 |  3191 |       816 |             25.6 |
| 2026-05 |  4302 |      1427 |             33.2 |
| 2026-06 |  4235 |      1427 |             33.7 |


## Q36 [C] Proactive-outreach list: negative feedback near a failure
*Customers with negative feedback within 14 days of a failed payment or a CSAT <= 2 ticket.*

rows: **28**  |  OK 

| customer_id   |   negative_feedbacks |   distinct_event_types | latest_negative_feedback   | example_event   |
|:--------------|---------------------:|-----------------------:|:---------------------------|:----------------|
| CUST003181    |                    2 |                      1 | 2023-09-07                 | Failed payment  |
| CUST005732    |                    2 |                      1 | 2026-06-06                 | Low-CSAT ticket |
| CUST000079    |                    1 |                      1 | 2025-11-03                 | Failed payment  |
| CUST001105    |                    1 |                      1 | 2020-09-16                 | Failed payment  |
| CUST001146    |                    1 |                      1 | 2022-02-18                 | Failed payment  |
| CUST001296    |                    1 |                      1 | 2020-06-15                 | Failed payment  |
| CUST001463    |                    1 |                      1 | 2023-04-17                 | Failed payment  |
| CUST001568    |                    1 |                      1 | 2024-08-24                 | Failed payment  |
| CUST001764    |                    1 |                      1 | 2020-12-15                 | Failed payment  |
| CUST001903    |                    1 |                      1 | 2025-10-01                 | Low-CSAT ticket |


## Q37 [C] Customer health score (0-100)
*Composite 0-100 health score from recency, payment failures, CSAT, tenure and plan; ranked by risk.*

rows: **200**  |  OK 

| customer_id   | plan_name   |   days_since_view |   fail_rate |   avg_csat |   tenure_days |   health_score |   risk_score |
|:--------------|:------------|------------------:|------------:|-----------:|--------------:|---------------:|-------------:|
| CUST003149    | Basic       |                98 |       0.25  |       1    |           264 |            6.6 |         93.4 |
| CUST004701    | Basic       |                73 |       0.25  |       1.33 |           268 |           14   |         86   |
| CUST000702    | Standard    |               140 |       0.273 |       2    |           349 |           15.8 |         84.2 |
| CUST000026    | Basic       |               119 |       0.286 |       3    |           212 |           15.9 |         84.1 |
| CUST004099    | Basic       |                62 |       0.25  |       1    |           264 |           15.9 |         84.1 |
| CUST000719    | Basic       |               117 |       0.167 |       1    |           360 |           16.3 |         83.7 |
| CUST002302    | Basic       |               171 |       0.267 |       2    |           611 |           16.4 |         83.6 |
| CUST002514    | Basic       |                96 |       0.25  |       3    |           379 |           18.2 |         81.8 |
| CUST000058    | Basic       |               129 |       0.286 |       3.5  |           210 |           18.4 |         81.6 |
| CUST006390    | Basic       |               176 |       0.375 |       3.5  |           242 |           18.8 |         81.2 |
