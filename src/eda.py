"""EDA figure factory - 27 numbered visualisations (PRD requires >= 20) saved to reports/figures/eda/.
Run:  python -m src.eda"""
from __future__ import annotations
import warnings; warnings.filterwarnings("ignore")
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns, pandas as pd, numpy as np
from src.utils.config import PROCESSED, REPORTS

OUT = REPORTS / "figures" / "eda"; OUT.mkdir(parents=True, exist_ok=True)
RED, DARK, GREY = "#E50914", "#221F1F", "#8C8C8C"
sns.set_theme(style="whitegrid")
T = {n: pd.read_csv(PROCESSED / f"{n}.csv") for n in ["customers", "subscriptions", "subscription_plans", "content", "viewing_activity",
                                                      "payments", "support_tickets", "customer_feedback", "churn_labels"]}
F = pd.read_csv(PROCESSED / "customer_features.csv")
F["tenure_bucket"] = pd.cut(F.customer_tenure_days, [-1, 180, 365, 730, 1460, 4000], labels=["<6m", "6-12m", "1-2y", "2-4y", "4y+"])
F["fail_hist"] = pd.cut(F.failed_payment_rate, [-.01, 0, .1, .2, 1], labels=["none", "<=10%", "10-20%", ">20%"])
F["ticket_vol"] = F.support_ticket_count.clip(upper=4).astype(int).astype(str).replace({"4": "4+"})
for t, c in [("payments", "payment_date"), ("viewing_activity", "viewing_date"), ("support_tickets", "ticket_date"), ("churn_labels", "churn_date"), ("customers", "registration_date")]:
    T[t][c] = pd.to_datetime(T[t][c])
REG = []
def fig(title):
    def deco(fn):
        REG.append((title, fn)); return fn
    return deco
def bar_churn(col, title, order=None, top=None):
    g = (F.groupby(col, observed=True).churned.agg(["mean", "size"]))
    if order is not None: g = g.reindex(order)
    else: g = g.sort_values("mean", ascending=False)
    if top: g = g.head(top)
    plt.figure(figsize=(8, 4.2)); ax = (g["mean"] * 100).plot.bar(color=RED, label="_nolegend_"); ax.axhline(F.churned.mean() * 100, ls="--", c=DARK, lw=1, label="overall 24.9%")
    for i, (m, n) in enumerate(zip(g["mean"], g["size"])): ax.text(i, m * 100 + .4, f"n={n}", ha="center", fontsize=7, color=GREY)
    plt.ylabel("churn rate %"); plt.xlabel(""); plt.title(title); plt.legend(); plt.xticks(rotation=40 if len(g) > 6 else 0, ha="right" if len(g) > 6 else "center")

@fig("Customers by country (top 15)")
def _():
    plt.figure(figsize=(8, 4.5)); T["customers"].country.value_counts().head(15)[::-1].plot.barh(color=RED); plt.title("Customers by country (top 15)")
@fig("Age distribution")
def _():
    plt.figure(figsize=(7, 4)); sns.histplot(T["customers"].age, bins=40, color=RED); plt.title("Customer age distribution (cleaned)")
@fig("Acquisition channel mix")
def _():
    plt.figure(figsize=(6.5, 4)); T["customers"].acquisition_channel.value_counts().plot.barh(color=DARK); plt.title("Customers by acquisition channel")
@fig("Account segment mix")
def _():
    plt.figure(figsize=(5, 5)); T["customers"].customer_segment.value_counts().plot.pie(autopct="%1.0f%%", colors=[RED, DARK, GREY, "#B81D24"]); plt.ylabel(""); plt.title("Account type")
@fig("Current plan distribution")
def _():
    plt.figure(figsize=(5.5, 4)); F.current_plan.value_counts().plot.bar(color=[RED, DARK, GREY]); plt.title("Customers by current plan"); plt.xticks(rotation=0)
@fig("Revenue mix by plan")
def _():
    p = T["payments"].merge(T["subscriptions"][["subscription_id", "monthly_price"]], on="subscription_id")
    p = p.merge(T["subscription_plans"][["plan_name", "monthly_price"]], on="monthly_price")
    p = p[p.payment_status == "Success"]; p["m"] = p.payment_date.dt.to_period("M")
    pv = p[p.payment_date >= "2024-06-01"].pivot_table(index="m", columns="plan_name", values="amount_x" if "amount_x" in p else "amount", aggfunc="sum")
    plt.figure(figsize=(9, 4.2)); pv.plot.area(ax=plt.gca(), color=[GREY, RED, DARK], alpha=.85); plt.title("Monthly revenue by plan (successful payments)"); plt.ylabel("USD")
@fig("Cancellations over time")
def _():
    c = T["churn_labels"].query("churned == True").copy(); c["m"] = c.churn_date.dt.to_period("M").astype(str)
    plt.figure(figsize=(8.5, 4)); c.groupby("m").size().plot(marker="o", color=RED); plt.title("Cancellations per month"); plt.xticks(rotation=40)
@fig("Cancellations over time by plan")
def _():
    d = F[["customer_id", "current_plan"]].merge(T["churn_labels"], on="customer_id"); d = d[d.churned]; d["m"] = d.churn_date.dt.to_period("M").astype(str)
    pv = d.pivot_table(index="m", columns="current_plan", values="customer_id", aggfunc="count").fillna(0)
    plt.figure(figsize=(9, 4.2)); pv.plot.bar(stacked=True, ax=plt.gca(), color=[GREY, RED, DARK]); plt.title("Cancellations per month by plan"); plt.xticks(rotation=40)
@fig("Cancellation reasons")
def _():
    plt.figure(figsize=(8, 4.5)); T["churn_labels"].churn_reason.value_counts().head(10)[::-1].plot.barh(color=RED); plt.title("Top cancellation reasons")
@fig("Watch-time distribution")
def _():
    plt.figure(figsize=(7.5, 4)); sns.histplot(T["viewing_activity"].watch_duration_minutes, bins=60, color=RED); plt.title("Watch minutes per session (after outlier capping)")
@fig("Completion % by content type")
def _():
    v = T["viewing_activity"].merge(T["content"], on="content_id"); plt.figure(figsize=(7, 4.2)); sns.boxplot(data=v, x="content_type", y="completion_percentage", color=RED); plt.title("Completion % by content type")
@fig("Device usage")
def _():
    plt.figure(figsize=(5.5, 5.5)); T["viewing_activity"].device_type.value_counts().plot.pie(autopct="%1.0f%%"); plt.ylabel(""); plt.title("Sessions by device")
@fig("Avg watch time by device")
def _():
    plt.figure(figsize=(7, 4)); T["viewing_activity"].groupby("device_type").watch_duration_minutes.mean().sort_values().plot.barh(color=DARK); plt.title("Avg minutes per session by device")
@fig("Genre popularity")
def _():
    v = T["viewing_activity"].merge(T["content"], on="content_id"); plt.figure(figsize=(7.5, 4.5)); v.groupby("genre").watch_duration_minutes.sum().sort_values().plot.barh(color=RED); plt.title("Total watch minutes by genre")
@fig("Monthly active viewers")
def _():
    v = T["viewing_activity"].assign(m=lambda d: d.viewing_date.dt.to_period("M").astype(str)); a = v.groupby("m").customer_id.nunique()
    plt.figure(figsize=(8.5, 4)); a.plot(marker="o", color=RED); plt.title("Monthly active viewers (data shows a jump in May-Jun 2026)"); plt.xticks(rotation=40)
@fig("Churn by country")
def _(): bar_churn("country", "Churn rate by country", top=12)
@fig("Churn by plan")
def _(): bar_churn("current_plan", "Churn rate by plan")
@fig("Churn by tenure bucket")
def _(): bar_churn("tenure_bucket", "Churn rate by tenure", order=["<6m", "6-12m", "1-2y", "2-4y", "4y+"])
@fig("Churn by engagement tier")
def _(): bar_churn("engagement_tier", "Churn rate by engagement tier", order=["Low", "Medium", "High"])
@fig("Churn by payment-failure history")
def _(): bar_churn("fail_hist", "Churn rate by failed-payment history", order=["none", "<=10%", "10-20%", ">20%"])
@fig("Churn by support-ticket volume")
def _(): bar_churn("ticket_vol", "Churn rate by number of support tickets", order=["0", "1", "2", "3", "4+"])
@fig("Support ticket volume trend")
def _():
    t = T["support_tickets"].dropna(subset=["ticket_date"]).assign(m=lambda d: d.ticket_date.dt.to_period("M").astype(str)); s = t.groupby("m").size().tail(30)
    plt.figure(figsize=(9, 4)); s.plot(marker="o", color=RED); plt.title("Support tickets per month"); plt.xticks(rotation=45)
@fig("Resolution-time trend")
def _():
    t = T["support_tickets"].dropna(subset=["ticket_date"]).assign(m=lambda d: d.ticket_date.dt.to_period("M").astype(str)); s = t.groupby("m").resolution_time_hours.mean().tail(30)
    plt.figure(figsize=(9, 4)); s.plot(marker="o", color=DARK); plt.title("Avg resolution time (hours) per month"); plt.xticks(rotation=45)
@fig("Complaint category frequency")
def _():
    plt.figure(figsize=(7.5, 4)); T["support_tickets"].issue_category.value_counts()[::-1].plot.barh(color=RED); plt.title("Tickets by complaint category")
@fig("Complaint category vs CSAT")
def _():
    g = T["support_tickets"].groupby("issue_category").agg(csat=("customer_satisfaction_score", "mean"), res=("resolution_time_hours", "mean"), n=("ticket_id", "size"))
    plt.figure(figsize=(7, 4.5)); plt.scatter(g.res, g.csat, s=g.n / 4, c=RED, alpha=.7)
    for k, r in g.iterrows(): plt.annotate(k, (r.res, r.csat), fontsize=8, xytext=(4, 4), textcoords="offset points")
    plt.xlabel("avg resolution hours"); plt.ylabel("avg CSAT"); plt.title("Complaint category: resolution time vs CSAT (bubble = volume)")
@fig("Feedback rating distribution")
def _():
    fb = T["customer_feedback"]; plt.figure(figsize=(7, 4)); fb.groupby(["rating", "sentiment_validated"]).size().unstack().plot.bar(stacked=True, ax=plt.gca(), color=["#B81D24", GREY, "#2E8B57"]); plt.title("Review ratings by validated sentiment"); plt.xticks(rotation=0)
@fig("Failed-payment rate trend")
def _():
    p = T["payments"].assign(m=lambda d: d.payment_date.dt.to_period("M").astype(str), f=lambda d: (d.payment_status == "Failed")); s = p.groupby("m").f.mean().tail(36) * 100
    plt.figure(figsize=(9, 4)); s.plot(marker="o", color=RED); plt.title("Failed-payment rate % by month"); plt.xticks(rotation=45)
@fig("Feature correlation heatmap")
def _():
    cols = ["churned", "customer_tenure_days", "engagement_score", "watch_last_60d", "days_since_last_activity", "failed_payment_rate", "support_ticket_count",
            "avg_customer_satisfaction", "monthly_price", "login_frequency", "avg_watch_time_per_session", "customer_lifetime_value"]
    plt.figure(figsize=(8.5, 7)); sns.heatmap(F[cols].corr(), cmap="RdBu_r", center=0, annot=True, fmt=".2f", annot_kws={"size": 7}); plt.title("Correlation of key features with churn")

def run():
    for i, (title, fn) in enumerate(REG, 1):
        fn(); plt.tight_layout(); plt.savefig(OUT / f"{i:02d}.png", dpi=110, bbox_inches="tight"); plt.close("all")
    (OUT / "index.txt").write_text("\n".join(f"{i:02d}  {t}" for i, (t, _) in enumerate(REG, 1)))
    print(len(REG), "figures ->", OUT)

if __name__ == "__main__":
    run()
