"""
Model 3 - Customer Lifetime Value regression.

Target: customer_lifetime_value (= sum of successful payments to date).
Predictors EXCLUDE every payment-derived column (payment counts, failures) - otherwise the target is
almost an identity.  A naive baseline (tenure_months x monthly_price, capped at the 15 observed
billing cycles) is reported so the ML lift is honest.

Run:  python -m src.models.clv
"""
from __future__ import annotations
import warnings, numpy as np, pandas as pd, joblib
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split, cross_val_score, KFold
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.inspection import permutation_importance
from src.utils.config import MODELS, PROCESSED, RANDOM_STATE
from src.models.common import load_features, CLV_EXCLUDE, CATEGORICAL, savefig, dump_json
from src.models.churn import make_preprocessor
from sklearn.pipeline import Pipeline
warnings.filterwarnings("ignore")


def main():
    df = load_features()
    y = df["customer_lifetime_value"]
    feats = [c for c in df.columns if c not in CLV_EXCLUDE]
    X = df[feats]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=RANDOM_STATE)
    models = {
        "Linear Regression (Ridge)": Pipeline([("pre", make_preprocessor(feats, True)), ("m", Ridge(alpha=5.0))]),
        "Random Forest": Pipeline([("pre", make_preprocessor(feats, False)),
                                   ("m", RandomForestRegressor(n_estimators=120, min_samples_leaf=10, n_jobs=-1, random_state=RANDOM_STATE))]),
        "Gradient Boosting (HistGB)": Pipeline([("pre", make_preprocessor(feats, False)),
                                                ("m", HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=4,
                                                                                    min_samples_leaf=30, random_state=RANDOM_STATE))]),
    }
    # naive baseline
    base = np.minimum(Xte["customer_tenure_days"] / 30.0, 15) * Xte["monthly_price"]
    res = {"Baseline (tenure x price)": dict(MAE=mean_absolute_error(yte, base), RMSE=mean_squared_error(yte, base) ** .5, R2=r2_score(yte, base))}
    fitted = {}
    for n, m in models.items():
        cv_r2 = cross_val_score(m, Xtr, ytr, cv=KFold(4, shuffle=True, random_state=RANDOM_STATE), scoring="r2").mean()
        m.fit(Xtr, ytr); p = m.predict(Xte); fitted[n] = m
        res[n] = dict(MAE=mean_absolute_error(yte, p), RMSE=mean_squared_error(yte, p) ** .5, R2=r2_score(yte, p), CV_R2=cv_r2)
    out = pd.DataFrame(res).T.round(3); print(out.to_string())
    best = max([n for n in res if n in models], key=lambda n: res[n]["R2"])
    print("best:", best)
    out.to_csv(PROCESSED / "clv_model_comparison.csv")

    m = fitted[best]; p = m.predict(Xte)
    plt.figure(figsize=(5.4, 5)); plt.scatter(yte, p, s=6, alpha=.4); lim = [0, max(yte.max(), p.max())]
    plt.plot(lim, lim, "--", c="grey"); plt.xlabel("Actual CLV ($)"); plt.ylabel("Predicted CLV ($)"); plt.title(f"CLV - {best}")
    savefig("clv_actual_vs_pred")
    pi = permutation_importance(m, Xte, yte, scoring="r2", n_repeats=3, random_state=RANDOM_STATE, n_jobs=1)
    imp = pd.Series(pi.importances_mean, index=feats).sort_values(ascending=False)
    plt.figure(figsize=(7, 5)); imp.head(12)[::-1].plot.barh(color="#E50914"); plt.title("CLV drivers (permutation importance, R2 drop)")
    savefig("clv_importance")
    final = Pipeline(m.steps).fit(X, y)
    full_pred = pd.DataFrame({"customer_id": df.customer_id, "predicted_clv": final.predict(X).round(2)})
    full_pred.to_csv(PROCESSED / "clv_predictions.csv", index=False)
    joblib.dump({"model": final, "features": feats}, MODELS / "clv_model.joblib")
    dump_json({"best_model": best, "results": res, "top_drivers": imp.head(10).to_dict()}, "clv_metrics.json")


if __name__ == "__main__":
    main()
