"""
Capability 1 - Text-to-SQL.

question -> (LLM | offline template) SQL -> validation layer -> read-only execution (row cap + timeout)
         -> plain-language answer.  One automatic repair attempt on validation/execution errors.
Every attempt is logged to logs/copilot_query_log.jsonl.
"""
from __future__ import annotations
import pandas as pd
from src.database import db
from src.llm import sql_guard
from src.llm.llm_client import LLMClient, LLMError
from src.llm.schema_context import schema_text, business_rules
from src.llm.offline_sql import offline_sql

SQL_SYSTEM = """You are a senior analytics engineer. Convert the user's question into ONE read-only SQL query.
Rules: output ONLY the SQL (no prose, no markdown). Use only the tables and columns in the schema.
{rules}

SCHEMA:
{schema}"""

ANSWER_SYSTEM = """You are a business analyst explaining a query result to a non-technical manager.
Use ONLY numbers that appear in the result table; never invent or estimate figures. 3-5 sentences, plain language.
If the table is truncated or empty, say so. Do not mention SQL unless asked."""


def summarize_df(df: pd.DataFrame, truncated: bool = False) -> str:
    """Deterministic fallback explanation (also used when the LLM is unavailable)."""
    if df.empty:
        return "The query returned no rows."
    if df.shape == (1, 1):
        return f"The answer is **{df.iat[0, 0]}** ({df.columns[0]})."
    num = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    first = df.columns[0]
    s = f"The query returned {len(df)} row(s){' (truncated at the row cap)' if truncated else ''}. "
    if num and first not in num:
        m = num[-1]
        top, bot = df.iloc[0], df.iloc[-1]
        s += f"The first row is **{top[first]}** with {m} = {top[m]}"
        if len(df) > 1: s += f"; the last shown is {bot[first]} with {m} = {bot[m]}"
        s += "."
    return s


def generate_sql(question: str, client: LLMClient, feedback: str = "", previous_sql: str = "") -> tuple[str, str]:
    """returns (sql, mode)"""
    if client.is_live:
        user = question if not feedback else f"{question}\n\nYour previous SQL:\n{previous_sql}\nFailed with: {feedback}\nReturn a corrected query."
        raw = client.complete(SQL_SYSTEM.format(rules=business_rules(), schema=schema_text()), user, max_tokens=700)
        return sql_guard.extract_sql(raw), "llm"
    res = offline_sql(question)
    if res is None:
        raise LLMError("No LLM configured and the question did not match any built-in template. "
                       "Set ANTHROPIC_API_KEY / OPENAI_API_KEY (or run Ollama) for free-form questions.")
    return res[0], "offline-template"


def ask(question: str, client: LLMClient | None = None) -> dict:
    client = client or LLMClient()
    sch = db.schema()
    out = dict(question=question, sql="", mode="", status="error", errors=[], df=pd.DataFrame(), truncated=False,
               answer="", llm=client.label)
    feedback, prev = "", ""
    for attempt in range(2):
        try:
            sql, mode = generate_sql(question, client, feedback, prev)
        except LLMError as e:
            out["errors"] = [str(e)]; out["answer"] = str(e)
            sql_guard.log_query(question, "", "generation_failed", str(e)); return out
        out.update(sql=sql, mode=mode)
        v = sql_guard.validate(sql, sch)
        if not v.ok:
            sql_guard.log_query(question, sql, "blocked", "; ".join(v.errors))
            out["errors"] = v.errors; feedback, prev = "; ".join(v.errors), sql
            if attempt == 0 and client.is_live: continue
            out["status"] = "blocked"; out["answer"] = "The generated query was blocked by the safety validator: " + "; ".join(v.errors)
            return out
        try:
            df, trunc = db.run_query(v.sql)
        except Exception as e:
            sql_guard.log_query(question, sql, "exec_error", str(e))
            out["errors"] = [str(e)]; feedback, prev = str(e), sql
            if attempt == 0 and client.is_live: continue
            out["status"] = "exec_error"; out["answer"] = f"The query failed to execute: {e}"
            return out
        sql_guard.log_query(question, v.sql, "ok", rows=len(df))
        out.update(sql=v.sql, df=df, truncated=trunc, status="ok", errors=[])
        break
    # explanation
    if client.is_live:
        try:
            out["answer"] = client.complete(ANSWER_SYSTEM, f"Question: {question}\n\nResult table (first 25 rows):\n{out['df'].head(25).to_markdown(index=False)}"
                                            f"\n\nTotal rows: {len(out['df'])}{' (truncated)' if out['truncated'] else ''}", max_tokens=350)
        except LLMError:
            out["answer"] = summarize_df(out["df"], out["truncated"])
    else:
        out["answer"] = summarize_df(out["df"], out["truncated"])
    return out
