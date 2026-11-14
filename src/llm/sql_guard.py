"""
Validation layer for LLM-generated SQL.  Non-negotiable rules from the PRD:
  1. SELECT (or WITH ... SELECT) only, single statement
  2. INSERT / UPDATE / DELETE / DROP / ALTER / TRUNCATE (and other write/admin verbs) are blocked BEFORE execution
  3. Table and column names are checked against the real schema
  4. Row cap + timeout are enforced at execution (see src/database/db.py)
  5. Every query is logged (question, SQL, status) to logs/copilot_query_log.jsonl
"""
from __future__ import annotations
import json, re, time
from dataclasses import dataclass, field
from src.utils.config import LOG_DIR

BLOCKED = {"INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", "CREATE", "GRANT", "REVOKE", "ATTACH", "DETACH",
           "PRAGMA", "COPY", "EXEC", "EXECUTE", "VACUUM", "REPLACE", "MERGE", "CALL", "SET", "RESET", "LOAD_EXTENSION",
           "PG_SLEEP", "PG_READ_FILE", "LO_IMPORT", "DBLINK", "INTO"}
# identifiers that are SQL syntax / functions rather than columns
KEYWORDS = set("""
SELECT FROM WHERE GROUP BY ORDER HAVING LIMIT OFFSET JOIN LEFT RIGHT INNER OUTER FULL CROSS ON AS AND OR NOT IN IS NULL LIKE ILIKE
BETWEEN CASE WHEN THEN ELSE END DISTINCT UNION ALL EXISTS WITH RECURSIVE OVER PARTITION ROWS RANGE PRECEDING FOLLOWING CURRENT ROW
UNBOUNDED ASC DESC TRUE FALSE NULLS FIRST LAST FILTER INTERVAL DATE CAST NUMERIC INTEGER INT TEXT VARCHAR FLOAT REAL DOUBLE PRECISION
COUNT SUM AVG MIN MAX ROUND COALESCE NULLIF ABS RANK DENSE_RANK ROW_NUMBER NTILE LAG LEAD FIRST_VALUE LAST_VALUE PERCENT_RANK CUME_DIST
LEAST GREATEST LENGTH LOWER UPPER SUBSTR SUBSTRING TRIM REPLACE CONCAT DATE_TRUNC EXTRACT TO_CHAR STRFTIME JULIANDATE JULIANDAY
YEAR MONTH DAY WEEK QUARTER EPOCH NOW CURRENT_DATE CURRENT_TIMESTAMP DATETIME LIMIT WINDOW USING EXCEPT INTERSECT ANY SOME
STDDEV VARIANCE MEDIAN PERCENTILE_CONT WITHIN MOD FLOOR CEIL CEILING POWER SQRT LN LOG EXP SIGN TYPEOF BOOLEAN BOOL TIMESTAMP
""".split())


@dataclass
class Validation:
    ok: bool
    sql: str = ""
    errors: list[str] = field(default_factory=list)


def _strip(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)                       # line comments
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)          # block comments
    return sql.strip()


def _mask_strings(sql: str) -> str:
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def extract_sql(text: str) -> str:
    """Pull SQL out of an LLM reply (handles ```sql fences and chatter)."""
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.S | re.I)
    if m: text = m.group(1)
    m = re.search(r"\b(WITH|SELECT)\b", text, flags=re.I)
    return text[m.start():].strip() if m else text.strip()


def validate(sql: str, schema: dict[str, list[str]]) -> Validation:
    errors: list[str] = []
    s = _strip(sql).rstrip(";").strip()
    if not s:
        return Validation(False, "", ["Empty query"])
    masked = _mask_strings(s)
    if ";" in masked:
        errors.append("Multiple statements are not allowed")
    if not re.match(r"^(SELECT|WITH)\b", masked, flags=re.I):
        errors.append("Only SELECT statements are permitted")
    for tok in re.findall(r"[A-Za-z_]+", masked):
        if tok.upper() in BLOCKED:
            errors.append(f"Blocked keyword: {tok.upper()}")
    if errors:
        return Validation(False, s, sorted(set(errors)))

    tables = {t.lower(): [c.lower() for c in cols] for t, cols in schema.items()}
    all_cols = {c for cols in tables.values() for c in cols}
    cte_names = {m.lower() for m in re.findall(r"(?:\bWITH\s+(?:RECURSIVE\s+)?|,\s*)([A-Za-z_]\w*)\s*(?:\([^)]*\))?\s+AS\s*\(", masked, flags=re.I)}

    # --- table check + alias map ---
    alias_map: dict[str, str] = {}
    for tbl, alias in re.findall(r"\b(?:FROM|JOIN)\s+([A-Za-z_][\w\.]*)(?:\s+(?:AS\s+)?([A-Za-z_]\w*))?", masked, flags=re.I):
        t = tbl.lower().split(".")[-1]
        if t in cte_names:
            if alias and alias.upper() not in KEYWORDS: alias_map[alias.lower()] = "__cte__"
            continue
        if t not in tables:
            errors.append(f"Unknown table: {tbl}")
            continue
        alias_map[t] = t
        if alias and alias.upper() not in KEYWORDS:
            alias_map[alias.lower()] = t
    # --- qualified column check (alias.column) against real tables ---
    for q, col in re.findall(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*|\*)", masked):
        q_l, c_l = q.lower(), col.lower()
        if c_l == "*": continue
        tgt = alias_map.get(q_l)
        if tgt and tgt != "__cte__" and c_l not in tables[tgt]:
            errors.append(f"Unknown column: {q}.{col}")
    # --- unqualified identifiers must exist somewhere in the schema or be defined in the query ---
    defined = {a.lower() for a in re.findall(r"\bAS\s+([A-Za-z_]\w*)", masked, flags=re.I)}
    defined |= cte_names | set(alias_map)
    defined |= {w.lower() for w in re.findall(r"\bAS\s*\(\s*", masked)}  # noqa
    for cte_cols in re.findall(r"\b[A-Za-z_]\w*\s*\(([^)]*)\)\s+AS\s*\(", masked, flags=re.I):   # WITH x(a,b) AS (
        defined |= {c.strip().lower() for c in cte_cols.split(",")}
    no_dots = re.sub(r"\b[A-Za-z_]\w*\.[A-Za-z_]\w*", " ", masked)       # qualified refs handled above
    no_dots = re.sub(r"'[^']*'", " ", no_dots)
    for ident in set(re.findall(r"\b[A-Za-z_]\w*\b", no_dots)):
        i = ident.lower()
        if i.upper() in KEYWORDS or i in all_cols or i in tables or i in defined: continue
        if re.fullmatch(r"[a-z]", i): continue                            # single-letter aliases/labels
        if re.search(rf"\b{re.escape(ident)}\s*\(", no_dots):             # function call
            continue
        errors.append(f"Unknown identifier: {ident}")
    return Validation(not errors, s, sorted(set(errors)))


def log_query(question: str, sql: str, status: str, detail: str = "", rows: int | None = None, source: str = "text_to_sql") -> None:
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "source": source, "question": question,
           "generated_sql": sql, "status": status, "detail": detail, "rows": rows}
    with open(LOG_DIR / "copilot_query_log.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
