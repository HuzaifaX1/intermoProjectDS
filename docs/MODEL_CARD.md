# Model card & model-selection justification

## 1. Churn classifier
**Task:** predict `churned` (24.9% positive) for each customer. **Used for:** ranking active customers for retention outreach - not for automated adverse decisions.

| Candidate (5-fold CV on train, class-weight balanced) | ROC-AUC | PR-AUC | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 0.662 ± 0.020 | 0.387 | 0.346 | 0.614 | 0.443 |
| Random Forest | 0.661 ± 0.014 | 0.372 | 0.349 | 0.588 | 0.438 |
| HistGradientBoosting | 0.658 ± 0.014 | 0.378 | 0.351 | 0.601 | 0.443 |
| XGBoost | not run (library unavailable in the build sandbox; code auto-enables it if installed) | | | | |

**Choice - tuned, sigmoid-calibrated HistGradientBoosting.** The three families are statistically tied (differences < 1 SD), so the choice rests on secondary criteria: (1) non-linear boosting can capture threshold effects (e.g. failure rate > 20%), (2) calibration makes the probabilities usable in expected-value targeting, (3) fold-to-fold variance is lower than logistic regression (SD 0.014 vs 0.020). *Logistic regression is a defensible alternative* (simplest, equally accurate) - the final model can be swapped by changing one line.
Hyper-parameters (randomized search, 8 iterations, CV AUC): depth 2, 150 iterations, lr 0.08, min_samples_leaf 120, L2 = 1 → a deliberately shallow model, because the signal is weak and noisy.

**Held-out test (n = 1,600, used once):** ROC-AUC 0.650 · PR-AUC 0.369 · precision 0.357 · recall 0.503 · F1 0.418 · Brier 0.177 · confusion matrix [[842, 360], [198, 200]] · **top-decile churn 44.4% vs 24.9% base = 1.78× lift**.

**Threshold 0.29** = maximises expected retention value (offer cost $4, 30% save rate, 6 months × $13.42 average price) *subject to* contacting ≤ 35% of customers; chosen on out-of-fold train predictions. Unconstrained optimum was 0.18 (flags 76% of customers - not operationally realistic); max-F1 is 0.25. These assumptions are illustrative and editable (`src/models/churn.py`).

**Drivers (permutation importance, test):** tenure, failed-payment rate, average support CSAT, recent watch time (60/90 days), ticket count.
**Known limitations:** modest discrimination (noisy label); probabilities are cross-sectional (not a time-to-event model); synthetic data - behaviour continues after churn dates; no fairness audit (no protected attributes are used as intended levers, but `gender`/`age`/`country` are features - review before any real use).

## 2. Segmentation (K-Means, K = 7)
Features: engagement score, login frequency (log), minutes/session, last-60-day watch (log), failed-payment rate, tenure, CSAT, tickets (log), price - standardised.
Silhouette 0.157 (K=2) → ~0.12 for K = 4-10: **no sharp cluster structure**. K = 7 was chosen as the largest K in [4, 7] within 0.01 of the best silhouette (business actionability), stated as a judgement call. Segments differ strongly in churn (43% → 17%) and value, which is what matters operationally.

## 3. CLV regression
Target: sum of successful payments. Inputs exclude all payment-derived columns. HistGB: R² 0.979, MAE $9.80, RMSE $13.42 vs naive (tenure × price, capped at 15 cycles) R² 0.958, MAE $12.38 → **21% lower MAE** than the baseline. Ridge underperforms (R² 0.84) because CLV is multiplicative (tenure × price).
