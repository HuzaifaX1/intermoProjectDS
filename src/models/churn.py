"""
Model 1 - Churn prediction (binary classification).

Pipeline: stratified 80/20 split -> 5-fold CV model comparison on TRAIN only (LogReg, RandomForest,
HistGradientBoosting, + XGBoost if installed) -> randomized hyper-parameter search on the best tree
model -> probability calibration -> business threshold chosen on OUT-OF-FOLD train predictions
(the test set is touched once, for the final report).

Run:  python -m src.models.churn
"""
from __future__ import annotations
import warnings, json
import numpy as np, pandas as pd, joblib
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate, cross_val_predict, RandomizedSearchCV
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
                             average_precision_score, confusion_matrix, roc_curve, precision_recall_curve,
                             brier_score_loss, ConfusionMatrixDisplay)
from src.utils.config import MODELS, PROCESSED, RANDOM_STATE
from src.models.common import (load_features, CATEGORICAL, CHURN_EXCLUDE, TARGET, ID, savefig, dump_json)

warnings.filterwarnings("ignore")

# ---- business assumptions for threshold selection (explicit & editable) ----
OFFER_COST = 4.00            # USD cost of one retention offer (discount / credit)
OFFER_SUCCESS_RATE = 0.30    # share of would-be churners an offer actually saves
SAVED_MONTHS = 6             # months of revenue a saved customer is assumed to keep paying
CAPACITY_SHARE = 0.35        # retention team can only contact ~35% of the base per cycle


def get_xy(df: pd.DataFrame):
    feats = [c for c in df.columns if c not in CHURN_EXCLUDE]
    return df[feats], df[TARGET], feats


def make_preprocessor(feats: list[str], scale: bool) -> ColumnTransformer:
    cat = [c for c in CATEGORICAL if c in feats]
    num = [c for c in feats if c not in cat]
    return ColumnTransformer([
        ("num", StandardScaler() if scale else "passthrough", num),
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20, sparse_output=False), cat),
    ])


def candidates(feats):
    c = {
        "Logistic Regression": Pipeline([("pre", make_preprocessor(feats, True)),
                                         ("clf", LogisticRegression(max_iter=2000, C=0.3, class_weight="balanced"))]),
        "Random Forest": Pipeline([("pre", make_preprocessor(feats, False)),
                                   ("clf", RandomForestClassifier(n_estimators=150, min_samples_leaf=20, max_features="sqrt",
                                                                  class_weight="balanced", n_jobs=-1, random_state=RANDOM_STATE))]),
        "Gradient Boosting (HistGB)": Pipeline([("pre", make_preprocessor(feats, False)),
                                                ("clf", HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_depth=3,
                                                                                       min_samples_leaf=40, l2_regularization=1.0,
                                                                                       class_weight="balanced", random_state=RANDOM_STATE))]),
    }
    try:  # optional
        from xgboost import XGBClassifier
        c["XGBoost"] = Pipeline([("pre", make_preprocessor(feats, False)),
                                 ("clf", XGBClassifier(n_estimators=300, learning_rate=0.03, max_depth=3, subsample=0.8,
                                                       colsample_bytree=0.8, scale_pos_weight=3, eval_metric="logloss",
                                                       random_state=RANDOM_STATE, n_jobs=-1))])
    except ImportError:
        pass
    return c


def expected_value(y_true, proba, thr):
    """Net USD value of sending retention offers to everyone with proba >= thr."""
    flag = proba >= thr
    tp = int((flag & (y_true == 1)).sum()); fp = int((flag & (y_true == 0)).sum())
    return tp, fp


def main():
    df = load_features()
    X, y, feats = get_xy(df)
    price = df["monthly_price"]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE)
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    scoring = {"accuracy": "accuracy", "precision": "precision", "recall": "recall", "f1": "f1", "roc_auc": "roc_auc",
               "pr_auc": "average_precision"}

    # ---------- 1. model comparison (CV on train) ----------
    rows = {}
    for name, pipe in candidates(feats).items():
        r = cross_validate(pipe, Xtr, ytr, cv=cv, scoring=scoring, n_jobs=1)
        rows[name] = {k.replace("test_", ""): (v.mean(), v.std()) for k, v in r.items() if k.startswith("test_")}
        print(f"{name:28s} AUC {rows[name]['roc_auc'][0]:.4f} +/- {rows[name]['roc_auc'][1]:.4f}  "
              f"recall {rows[name]['recall'][0]:.3f}  precision {rows[name]['precision'][0]:.3f}")
    cmp = pd.DataFrame({m: {k: f"{v[0]:.3f} ± {v[1]:.3f}" for k, v in d.items()} for m, d in rows.items()}).T
    cmp.to_csv(PROCESSED / "churn_model_comparison.csv")

    # ---------- 2. tune the best tree-based model ----------
    # tune the boosting model (fast on CPU); Random Forest tuning is skipped to keep the run under a few minutes
    best_tree = "Gradient Boosting (HistGB)"
    base = candidates(feats)[best_tree]
    if "Gradient" in best_tree:
        space = {"clf__learning_rate": [0.02, 0.03, 0.05, 0.08], "clf__max_depth": [2, 3, 4],
                 "clf__min_samples_leaf": [20, 40, 80, 120], "clf__l2_regularization": [0.5, 1, 3, 10],
                 "clf__max_iter": [100, 150, 250]}
    else:
        space = {"clf__min_samples_leaf": [5, 10, 15, 30, 50], "clf__max_features": ["sqrt", 0.3, 0.5],
                 "clf__n_estimators": [150, 250]}
    search = RandomizedSearchCV(base, space, n_iter=8, scoring="roc_auc", cv=cv, random_state=RANDOM_STATE, n_jobs=1)
    search.fit(Xtr, ytr)
    print("best params:", search.best_params_, " CV AUC", round(search.best_score_, 4))
    tuned = search.best_estimator_
    cands = {**{n: None for n in rows}, f"{best_tree} (tuned)": tuned}
    final_name = f"{best_tree} (tuned)" if search.best_score_ >= rows[best_tree]["roc_auc"][0] else best_tree
    if rows["Logistic Regression"]["roc_auc"][0] > max(search.best_score_, rows[best_tree]["roc_auc"][0]) + 0.01:
        final_name = "Logistic Regression"           # prefer a clearly better simpler model
    chosen = {"Logistic Regression": candidates(feats)["Logistic Regression"], best_tree: candidates(feats)[best_tree],
              f"{best_tree} (tuned)": tuned}[final_name]

    # ---------- 3. calibrated final model + out-of-fold scores for threshold choice ----------
    final = CalibratedClassifierCV(chosen, method="sigmoid", cv=4)
    oof = cross_val_predict(CalibratedClassifierCV(chosen, method="sigmoid", cv=3), Xtr, ytr, cv=StratifiedKFold(4, shuffle=True, random_state=RANDOM_STATE), method="predict_proba")[:, 1]
    final.fit(Xtr, ytr)
    proba = final.predict_proba(Xte)[:, 1]

    # ---------- 4. business threshold from OOF train predictions ----------
    avg_value = float(price.mean()) * SAVED_MONTHS
    grid = np.round(np.arange(0.10, 0.70, 0.01), 2)
    tbl = []
    for t in grid:
        tp, fp = expected_value(ytr.values, oof, t)
        fn = int(((oof < t) & (ytr.values == 1)).sum())
        value = tp * OFFER_SUCCESS_RATE * avg_value - (tp + fp) * OFFER_COST
        tbl.append(dict(threshold=t, flagged=tp + fp, precision=tp / max(tp + fp, 1), recall=tp / max(tp + fn, 1),
                        f1=2 * tp / max(2 * tp + fp + fn, 1), net_value_usd=value))
    tbl = pd.DataFrame(tbl)
    tbl["flagged_share"] = tbl.flagged / len(ytr)
    feasible = tbl[tbl.flagged_share <= CAPACITY_SHARE]          # respect outreach capacity
    thr = float(feasible.loc[feasible.net_value_usd.idxmax(), "threshold"])
    thr_unconstrained = float(tbl.loc[tbl.net_value_usd.idxmax(), "threshold"])
    thr_f1 = float(tbl.loc[tbl.f1.idxmax(), "threshold"])
    tbl.to_csv(PROCESSED / "churn_threshold_analysis.csv", index=False)
    print(f"threshold (max value s.t. capacity {CAPACITY_SHARE:.0%}) = {thr} | unconstrained = {thr_unconstrained} | max-F1 = {thr_f1}")

    # ---------- 5. final test-set evaluation (touched once) ----------
    pred = (proba >= thr).astype(int)
    metrics = dict(
        final_model=final_name, best_params=search.best_params_, threshold=thr, threshold_max_f1=thr_f1, threshold_unconstrained_value=thr_unconstrained,
        accuracy=accuracy_score(yte, pred), precision=precision_score(yte, pred), recall=recall_score(yte, pred),
        f1=f1_score(yte, pred), roc_auc=roc_auc_score(yte, proba), pr_auc=average_precision_score(yte, proba),
        brier=brier_score_loss(yte, proba), baseline_churn_rate=float(yte.mean()),
        confusion_matrix=confusion_matrix(yte, pred).tolist(), n_train=len(Xtr), n_test=len(Xte),
        cv_comparison={m: {k: v[0] for k, v in d.items()} for m, d in rows.items()},
        business_assumptions=dict(offer_cost=OFFER_COST, offer_success_rate=OFFER_SUCCESS_RATE, saved_months=SAVED_MONTHS, capacity_share=CAPACITY_SHARE,
                                  avg_monthly_price=float(price.mean())),
    )
    # lift in top decile
    order = np.argsort(-proba); top = order[: len(order) // 10]
    metrics["top_decile_churn_rate"] = float(yte.values[top].mean())
    metrics["top_decile_lift"] = metrics["top_decile_churn_rate"] / metrics["baseline_churn_rate"]
    print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in metrics.items()
                      if k not in ("cv_comparison", "business_assumptions", "best_params")}, indent=1))

    # ---------- 6. diagnostics plots ----------
    fpr, tpr, _ = roc_curve(yte, proba)
    plt.figure(figsize=(5.2, 4.6)); plt.plot(fpr, tpr, lw=2, label=f"AUC = {metrics['roc_auc']:.3f}")
    plt.plot([0, 1], [0, 1], "--", c="grey"); plt.xlabel("False positive rate"); plt.ylabel("True positive rate")
    plt.title("Churn model - ROC (test)"); plt.legend(); savefig("churn_roc")
    p, r, _ = precision_recall_curve(yte, proba)
    plt.figure(figsize=(5.2, 4.6)); plt.plot(r, p, lw=2, label=f"PR-AUC = {metrics['pr_auc']:.3f}")
    plt.axhline(yte.mean(), ls="--", c="grey", label="base rate"); plt.xlabel("Recall"); plt.ylabel("Precision")
    plt.title("Churn model - Precision/Recall (test)"); plt.legend(); savefig("churn_pr")
    ConfusionMatrixDisplay(confusion_matrix(yte, pred), display_labels=["Stayed", "Churned"]).plot(cmap="Blues", colorbar=False)
    plt.title(f"Confusion matrix @ threshold {thr:.2f}"); savefig("churn_confusion")
    fp_, mp_ = calibration_curve(yte, proba, n_bins=8, strategy="quantile")
    plt.figure(figsize=(5, 4.6)); plt.plot(mp_, fp_, "o-", label="model"); plt.plot([0, .6], [0, .6], "--", c="grey")
    plt.xlabel("Predicted probability"); plt.ylabel("Observed churn rate"); plt.title("Calibration (test)"); plt.legend(); savefig("churn_calibration")
    fig, ax = plt.subplots(figsize=(7, 4.4)); ax.plot(tbl.threshold, tbl.precision, label="precision")
    ax.plot(tbl.threshold, tbl.recall, label="recall"); ax.plot(tbl.threshold, tbl.f1, label="F1")
    ax2 = ax.twinx(); ax2.plot(tbl.threshold, tbl.net_value_usd, c="green", ls=":", label="net value (USD)")
    ax.axvline(thr, c="k", ls="--", lw=1); ax.set_xlabel("Decision threshold"); ax.legend(loc="upper left"); ax2.legend(loc="upper right")
    ax.set_title("Precision / recall trade-off and expected retention value"); savefig("churn_threshold")

    # permutation importance (on test, AUC)
    pi = permutation_importance(final, Xte, yte, scoring="roc_auc", n_repeats=3, random_state=RANDOM_STATE, n_jobs=1)
    imp = pd.Series(pi.importances_mean, index=feats).sort_values(ascending=False)
    imp.to_csv(PROCESSED / "churn_feature_importance.csv", header=["auc_drop"])
    plt.figure(figsize=(7, 5.5)); imp.head(15)[::-1].plot.barh(color="#E50914"); plt.xlabel("Drop in test ROC-AUC when shuffled")
    plt.title("Top churn drivers (permutation importance)"); savefig("churn_importance")

    # ---------- 7. persist ----------
    # honest scores for every customer: out-of-fold for train rows, held-out predictions for test rows
    scores = pd.Series(index=X.index, dtype=float)
    scores.loc[Xte.index] = proba
    scores.loc[Xtr.index] = oof
    out = pd.DataFrame({ID: df[ID], "churn_probability": scores.round(4)})
    out["risk_band"] = pd.cut(out.churn_probability, [-1, thr * 0.6, thr, 2], labels=["Low", "Medium", "High"])
    out.to_csv(PROCESSED / "churn_scores.csv", index=False)
    # deployable artefact: refit on ALL data
    deploy = CalibratedClassifierCV(chosen, method="sigmoid", cv=4).fit(X, y)
    joblib.dump({"model": deploy, "features": feats, "threshold": thr, "metrics": metrics,
                 "medians": X.select_dtypes("number").median().to_dict(),
                 "cat_modes": {c: X[c].mode().iat[0] for c in CATEGORICAL if c in X}}, MODELS / "churn_model.joblib")
    dump_json(metrics, "churn_metrics.json")
    print("saved models/churn_model.joblib")


if __name__ == "__main__":
    main()
