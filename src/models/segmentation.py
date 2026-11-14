"""
Model 2 - Customer segmentation (K-Means).

Features: engagement, billing, tenure, satisfaction, value.  K chosen with elbow (inertia) + silhouette.
Clusters are given business names from their centroid profile by a transparent rule set (see NAMING_RULES),
then reviewed by hand in the notebook.

Run:  python -m src.models.segmentation
"""
from __future__ import annotations
import numpy as np, pandas as pd, joblib
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, davies_bouldin_score
from sklearn.decomposition import PCA
from src.utils.config import MODELS, PROCESSED, RANDOM_STATE
from src.models.common import load_features, savefig, dump_json

SEG_FEATURES = ["engagement_score", "login_frequency", "avg_watch_time_per_session", "watch_last_60d",
                "failed_payment_rate", "customer_tenure_days", "avg_customer_satisfaction",
                "support_ticket_count", "monthly_price"]
SKEWED = ["login_frequency", "watch_last_60d", "support_ticket_count"]


def prep(df: pd.DataFrame) -> pd.DataFrame:
    X = df[SEG_FEATURES].copy()
    for c in SKEWED:
        X[c] = np.log1p(X[c])                    # tame heavy right tails before scaling
    return X


def name_cluster(z: pd.Series) -> tuple[str, str]:
    """z = centroid z-scores (0 = population average). Rule order matters (most specific first)."""
    eng, ten, fail, price, csat = (z["engagement_score"], z["customer_tenure_days"], z["failed_payment_rate"],
                                   z["monthly_price"], z["avg_customer_satisfaction"])
    if fail > 0.4:
        return "Billing-Friction Customers", "Frequent failed payments - involuntary churn risk; fix the payment method first."
    if eng < -0.9:
        return "Disengaged At-Risk", "Almost no recent viewing - highest churn exposure; needs re-activation, not discounts."
    if eng < -0.4:
        return "Fading Viewers", "Engagement is slipping below average; nudge with personalised content before they lapse."
    if eng > 0.3 and ten < -0.3:
        return "Engaged New Joiners", "Recent signups who are already highly engaged - habit-building and upsell candidates."
    if eng > 0.3:
        return "High-Value Loyal", "Long tenure and strong engagement - protect and reward."
    if price < -0.5:
        return "Budget Basic Subscribers", "Ad-supported low-price plan, average engagement - candidates for an upgrade offer."
    if price > 0.4:
        return "Premium Casual", "Pay for Premium but engage moderately - risk of downgrade; show premium value."
    if csat > 0.5:
        return "Support-Satisfied Core", "Had support contact and rated it highly - stable, loyal middle of the base."
    return "Steady Core", "Average engagement and tenure; the stable middle of the base."


def main():
    df = load_features()
    X = prep(df); scaler = StandardScaler().fit(X); Z = scaler.transform(X)
    ks = list(range(2, 11)); inertia, sil, dbi = [], [], []
    for k in ks:
        km = KMeans(k, n_init=10, random_state=RANDOM_STATE).fit(Z)
        inertia.append(km.inertia_); sil.append(silhouette_score(Z, km.labels_, sample_size=4000, random_state=RANDOM_STATE))
        dbi.append(davies_bouldin_score(Z, km.labels_))
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].plot(ks, inertia, "o-"); ax[0].set_title("Elbow (inertia)"); ax[0].set_xlabel("K")
    ax[1].plot(ks, sil, "o-", c="green"); ax[1].set_title("Silhouette score"); ax[1].set_xlabel("K")
    savefig("seg_k_selection")
    # pick K: best silhouette among K in [4, 7] (a business can act on 4-7 segments)
    # silhouette is low and almost flat across K (behavioural data has no sharp cluster structure), so among
    # K in [4,7] within 0.01 of the best silhouette we take the largest K: more actionable segments at no real quality cost.
    cand = [(k, s) for k, s in zip(ks, sil) if 4 <= k <= 7]
    best = max(s for _, s in cand)
    K = max(k for k, s in cand if s >= best - 0.01)
    print("K candidates", dict(zip(ks, np.round(sil, 3))), "-> chosen K =", K)

    km = KMeans(K, n_init=20, random_state=RANDOM_STATE).fit(Z)
    df["cluster"] = km.labels_
    zc = pd.DataFrame(km.cluster_centers_, columns=SEG_FEATURES)
    names = {}
    for i in range(K):
        n, d = name_cluster(zc.loc[i]); names[i] = (n, d)
    # de-duplicate names
    seen = {}
    for i in range(K):
        n, d = names[i]
        if n in seen: names[i] = (f"{n} ({seen[n] + 1})", d); seen[n] += 1
        else: seen[n] = 1
    df["segment_name"] = df.cluster.map(lambda i: names[i][0])
    df["segment_description"] = df.cluster.map(lambda i: names[i][1])

    prof = df.groupby("segment_name").agg(
        customers=("customer_id", "count"), share_pct=("customer_id", lambda s: 100 * len(s) / len(df)),
        churn_rate_pct=("churned", lambda s: 100 * s.mean()), avg_engagement=("engagement_score", "mean"),
        avg_tenure_days=("customer_tenure_days", "mean"), avg_failed_pay_rate=("failed_payment_rate", "mean"),
        avg_csat=("avg_customer_satisfaction", "mean"), avg_monthly_price=("monthly_price", "mean"),
        avg_clv=("customer_lifetime_value", "mean")).round(2).sort_values("churn_rate_pct", ascending=False)
    prof["description"] = [df.loc[df.segment_name == n, "segment_description"].iat[0] for n in prof.index]
    prof.to_csv(PROCESSED / "segment_profiles.csv")
    print(prof.drop(columns="description").to_string())

    df[["customer_id", "cluster", "segment_name"]].to_csv(PROCESSED / "customer_segments.csv", index=False)
    # PCA visual
    pc = PCA(2, random_state=RANDOM_STATE).fit_transform(Z)
    plt.figure(figsize=(8, 5.5))
    for n in sorted(df.segment_name.unique()):
        m = (df.segment_name == n).values; plt.scatter(pc[m, 0], pc[m, 1], s=6, alpha=.5, label=n)
    plt.legend(markerscale=3, fontsize=8); plt.title("Customer segments (PCA projection)"); plt.xlabel("PC1"); plt.ylabel("PC2")
    savefig("seg_pca")
    plt.figure(figsize=(9, 4.5)); hm = zc.copy(); hm.index = [names[i][0] for i in range(K)]
    import seaborn as sns; sns.heatmap(hm.round(2), annot=True, cmap="RdBu_r", center=0, fmt=".1f", cbar=False)
    plt.title("Cluster centroids (z-scores)"); savefig("seg_heatmap")

    joblib.dump({"scaler": scaler, "kmeans": km, "features": SEG_FEATURES, "skewed": SKEWED,
                 "names": {int(k): v for k, v in names.items()}}, MODELS / "segmentation_model.joblib")
    dump_json({"K": K, "silhouette_by_k": dict(zip(ks, sil)), "inertia_by_k": dict(zip(ks, inertia)),
               "davies_bouldin_by_k": dict(zip(ks, dbi))}, "segmentation_metrics.json")


if __name__ == "__main__":
    main()
