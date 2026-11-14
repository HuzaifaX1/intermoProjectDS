"""
Copilot router: one chat box -> the right capability.
LLM routing when a key is configured; deterministic regex routing otherwise.
"""
from __future__ import annotations
import re
from src.llm.llm_client import LLMClient, LLMError

INTENTS = ["customer_explain", "retention", "report", "rca", "support_insight", "sql"]
CUST = re.compile(r"\bCUST\d{6}\b", re.I)


def route(question: str, client: LLMClient | None = None) -> str:
    q = question.lower()
    client = client or LLMClient()
    if client.is_live:
        try:
            r = client.complete("Classify the analytics question into exactly one label from: customer_explain (why is a specific customer at risk), "
                                "retention (what should we do for a specific customer), report (generate weekly/monthly/quarterly report), "
                                "rca (why did churn change in a region/country), support_insight (what are customers complaining about / feedback themes), "
                                "sql (any numeric/aggregate question about the data). Reply with the label only.", question, max_tokens=10).strip().lower()
            if r in INTENTS: return r
        except LLMError:
            pass
    if CUST.search(question):
        return "retention" if re.search(r"retain|retention|offer|save|action|what should|recommend", q) else "customer_explain"
    if re.search(r"\b(weekly|monthly|quarterly)\b.*report|report", q): return "report"
    if re.search(r"why .*churn|root cause|churn (spike|increase|rose|jump)|what happened", q): return "rca"
    if re.search(r"complain|feedback|customers (are )?saying|themes?|reviews?|tickets? about|what do customers", q): return "support_insight"
    return "sql"


def detect_period(q: str) -> str:
    for k in ("weekly", "quarterly", "monthly"):
        if k in q.lower(): return k
    return "monthly"


def detect_country(q: str, known: list[str]) -> str | None:
    for c in sorted(known, key=len, reverse=True):
        if c.lower() in q.lower(): return c
    return {"usa": "United States", "us": "United States", "uk": "United Kingdom", "uae": "United Arab Emirates"}.get(
        next((w for w in re.findall(r"\b[A-Za-z]{2,3}\b", q.lower()) if w in ("usa", "us", "uk", "uae")), ""))
