"""Run: python -m pytest tests -q   (or python tests/test_project.py)"""
import sys, json
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.utils.config import PROCESSED, REPORTS
from src.database import db
from src.llm import sql_guard, grounding, orchestrator, text_to_sql, explainer, rca, reports
from src.llm.llm_client import LLMClient
from src.models.common import CHURN_EXCLUDE, CLV_EXCLUDE
from database import sql_builder as sb

SCH = db.schema()


# ---------------- data cleaning ----------------
def test_customers_clean():
    c = pd.read_csv(PROCESSED / "customers.csv")
    assert c.customer_id.is_unique and len(c) == 8000
    assert c.country.nunique() == 20 and "Unknown" not in set(c.country)
    assert c.age.between(13, 100).all()

def test_payments_resolved_and_positive():
    p = pd.read_csv(PROCESSED / "payments.csv")
    assert p.subscription_id.notna().all() and (p.amount > 0).all()

def test_referential_integrity():
    rep = json.loads((REPORTS / "data_quality_report.json").read_text())
    assert all(v == 0 for v in rep["referential_integrity"].values())

# ---------------- leakage ----------------
def test_no_label_leak_in_feature_set():
    f = pd.read_csv(PROCESSED / "customer_features.csv")
    feats = [c for c in f.columns if c not in CHURN_EXCLUDE]
    for banned in ("churn_date", "churn_reason", "subscription_status", "cancellation_date", "cancellation_reason", "churned"):
        assert banned not in feats
    assert "customer_lifetime_value" not in feats
    clv_feats = [c for c in f.columns if c not in CLV_EXCLUDE]
    assert "payment_attempts" not in clv_feats and "failed_payment_rate" not in clv_feats

def test_scores_are_probabilities_for_everyone():
    s = pd.read_csv(PROCESSED / "churn_scores.csv")
    assert len(s) == 8000 and s.churn_probability.between(0, 1).all()

# ---------------- SQL safety ----------------
def test_all_37_queries_valid_and_run():
    for q in sb.Q:
        sql = sb.sqlite_query(q[0]); assert sql_guard.validate(sql, SCH).ok, q[0]
    df, _ = db.run_query(sb.sqlite_query(3)); assert len(df) == 1

def test_validator_blocks_writes_and_unknowns():
    bad = ["DROP TABLE customers", "SELECT 1; DELETE FROM customers", "UPDATE customers SET age=1", "WITH x AS (SELECT 1) DELETE FROM customers",
           "SELECT * FROM users", "SELECT c.salary FROM customers c", "SELECT salary FROM customers", "SELECT * INTO t FROM customers",
           "SELECT 1 /* ; */ ; DROP TABLE customers"]
    for s in bad: assert not sql_guard.validate(s, SCH).ok, s
    assert sql_guard.validate("SELECT country, COUNT(*) AS n FROM customers GROUP BY country LIMIT 5", SCH).ok
    assert sql_guard.validate("SELECT * FROM customers WHERE city = 'drop table'", SCH).ok     # keyword inside a string literal is fine

def test_connection_is_read_only():
    try:
        with db.connect() as c: c.execute("DELETE FROM customers")
        assert False, "write succeeded"
    except Exception as e:
        assert "readonly" in str(e).lower() or "read-only" in str(e).lower()

def test_row_cap():
    df, trunc = db.run_query("SELECT * FROM viewing_activity", row_cap=50)
    assert len(df) == 50 and trunc

# ---------------- copilot ----------------
def test_grounding_check():
    facts = {"churn": 24.89, "n": 8000}
    assert grounding.ungrounded_numbers("Churn is 24.89% over 8000 customers", facts) == []
    assert grounding.ungrounded_numbers("Churn is 31.5%", facts) == ["31.5"]

def test_offline_text_to_sql():
    c = LLMClient(provider="offline")
    r = text_to_sql.ask("What is the churn rate by country?", c)
    assert r["status"] == "ok" and len(r["df"]) == 20
    r = text_to_sql.ask("write me a poem", c); assert r["status"] == "error"

def test_routing():
    c = LLMClient(provider="offline")
    assert orchestrator.route("Why did churn spike in India?", c) == "rca"
    assert orchestrator.route("Why is CUST000001 at risk?", c) == "customer_explain"
    assert orchestrator.route("Generate a monthly report", c) == "report"
    assert orchestrator.route("revenue by plan", c) == "sql"

def test_explainer_and_rca_and_report():
    ex = explainer.explain_customer("CUST000001"); assert 0 <= ex["churn_probability"] <= 1 and len(ex["drivers"]) == 5
    r = rca.investigate("India", "2026-05", LLMClient(provider="offline")); assert r["facts"]["country"] == "India" and len(r["steps"]) >= 6
    try: rca.investigate("India'; DROP TABLE customers;--"); assert False
    except ValueError: pass
    rep = reports.generate_report("monthly", LLMClient(provider="offline")); assert "Calculated facts" in rep["markdown"]

def test_llm_failure_falls_back(monkeypatch=None):
    c = LLMClient(provider="anthropic", model="x")          # no key / no network -> LLMError -> template fallback
    import os; os.environ.pop("ANTHROPIC_API_KEY", None)
    ex = explainer.explain_customer("CUST000001"); text, mode = explainer.narrate(ex, c); assert mode == "template"

def test_live_llm_path_with_mocked_http():
    """Exercise the LLM branches (generation, repair, DROP blocked, hallucinated narrative rejected) without network."""
    import os
    from src.llm import llm_client
    os.environ["ANTHROPIC_API_KEY"] = "test"
    calls = []
    def fake(url, headers, payload, timeout=60.0):
        user = payload["messages"][0]["content"]; calls.append(user[:40])
        if "Classify" in payload["system"]: return {"content": [{"type": "text", "text": "sql"}]}
        if "analytics engineer" in payload["system"]:
            if "DROPME" in user: return {"content": [{"type": "text", "text": "DROP TABLE customers"}]}      # malicious on every attempt
            if "Failed with" in user: return {"content": [{"type": "text", "text": "```sql\nSELECT COUNT(*) AS n FROM customers\n```"}]}
            return {"content": [{"type": "text", "text": "SELECT COUNT(*) AS n FROM customer"}]}     # wrong table -> repair
        if "business analyst" in payload["system"]: return {"content": [{"type": "text", "text": "There are 8000 customers."}]}
        return {"content": [{"type": "text", "text": "Churn probability is 99% because of 12345 failed payments."}]}   # hallucinated
    orig = llm_client._post; llm_client._post = fake
    try:
        c = LLMClient(provider="anthropic", model="x")
        r = text_to_sql.ask("how many customers", c)
        assert r["status"] == "ok" and r["mode"] == "llm" and int(r["df"].iat[0, 0]) == 8000      # repaired on 2nd attempt
        r = text_to_sql.ask("DROPME please", c); assert r["status"] == "blocked"
        ex = explainer.explain_customer("CUST000001"); text, mode = explainer.narrate(ex, c); assert mode == "template"   # hallucination rejected
    finally:
        llm_client._post = orig; os.environ.pop("ANTHROPIC_API_KEY", None)

if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    fail = 0
    for f in fns:
        try: f(); print("PASS", f.__name__)
        except Exception as e: fail += 1; print("FAIL", f.__name__, repr(e))
    sys.exit(1 if fail else 0)
