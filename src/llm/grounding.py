"""Anti-hallucination helper: every number in an LLM narrative must appear in the facts it was given."""
from __future__ import annotations
import re

_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*\.?\d*")


def _flatten(o, out):
    if isinstance(o, dict):
        for v in o.values(): _flatten(v, out)
    elif isinstance(o, (list, tuple)):
        for v in o: _flatten(v, out)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        out.add(float(o))
    elif isinstance(o, str):
        for m in _NUM.findall(o): out.add(_to_f(m))


def _to_f(s: str) -> float:
    try: return float(s.replace(",", ""))
    except ValueError: return float("nan")


def allowed_numbers(facts) -> set[float]:
    s: set[float] = set(); _flatten(facts, s)
    # derived forms people naturally write: rounded, percent<->fraction, abs
    extra = set()
    for x in s:
        extra |= {round(x), round(x, 1), round(x, 2), abs(x), round(x * 100, 1), round(x * 100), round(x / 100, 3)}
    return s | extra


def ungrounded_numbers(text: str, facts, ignore_small: bool = True) -> list[str]:
    ok = allowed_numbers(facts)
    bad = []
    for m in _NUM.findall(text):
        v = _to_f(m)
        if v != v: continue
        if ignore_small and abs(v) <= 12 and float(v).is_integer():   # '3 findings', list numbering, 'top 3'
            continue
        if v in (2024, 2025, 2026): continue
        if not any(abs(v - a) <= max(0.051, abs(a) * 0.006) for a in ok):
            bad.append(m)
    return bad
