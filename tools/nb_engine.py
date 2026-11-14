"""Minimal notebook builder + executor (no Jupyter needed): runs code cells in one shared namespace,
captures stdout, the value of the last expression (DataFrames -> HTML) and matplotlib figures (PNG),
and writes a standard .ipynb (nbformat 4) that opens in Jupyter/VS Code/GitHub with outputs already embedded."""
from __future__ import annotations
import ast, base64, io, json, sys, traceback, contextlib, uuid
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def _split_last_expr(src: str):
    tree = ast.parse(src)
    if tree.body and isinstance(tree.body[-1], ast.Expr):
        last = tree.body.pop()
        return compile(tree, "<cell>", "exec"), compile(ast.Expression(last.value), "<cell>", "eval")
    return compile(tree, "<cell>", "exec"), None


def run_cell(src: str, ns: dict) -> list[dict]:
    outs, buf = [], io.StringIO()
    try:
        body, last = _split_last_expr(src)
        with contextlib.redirect_stdout(buf):
            exec(body, ns)
            val = eval(last, ns) if last else None
    except Exception:
        outs.append({"output_type": "error", "ename": "Error", "evalue": "", "traceback": traceback.format_exc().splitlines()})
        raise
    finally:
        if buf.getvalue():
            outs.insert(0, {"output_type": "stream", "name": "stdout", "text": buf.getvalue().splitlines(True)})
    for num in plt.get_fignums():
        fig = plt.figure(num); b = io.BytesIO(); fig.savefig(b, format="png", dpi=110, bbox_inches="tight")
        outs.append({"output_type": "display_data", "metadata": {}, "data": {"image/png": base64.b64encode(b.getvalue()).decode(), "text/plain": ["<Figure>"]}})
    plt.close("all")
    if val is not None:
        if isinstance(val, (pd.DataFrame, pd.Series)):
            df = val.to_frame() if isinstance(val, pd.Series) else val
            outs.append({"output_type": "execute_result", "execution_count": None, "metadata": {},
                         "data": {"text/html": df.head(30).to_html(border=0, max_cols=30).splitlines(True), "text/plain": str(df.head(30)).splitlines(True)}})
        else:
            outs.append({"output_type": "execute_result", "execution_count": None, "metadata": {}, "data": {"text/plain": repr(val).splitlines(True)}})
    return outs


def build(cells: list[tuple[str, str]], path: str, execute: bool = True) -> None:
    ns: dict = {"__name__": "__main__"}
    nb_cells, n = [], 0
    for kind, src in cells:
        src = src.strip("\n")
        cid = uuid.uuid4().hex[:8]
        if kind == "md":
            nb_cells.append({"cell_type": "markdown", "id": cid, "metadata": {}, "source": src.splitlines(True)})
        else:
            outs = run_cell(src, ns) if execute else []
            n += 1
            for o in outs:
                if o["output_type"] == "execute_result": o["execution_count"] = n
            nb_cells.append({"cell_type": "code", "id": cid, "metadata": {}, "execution_count": n, "outputs": outs, "source": src.splitlines(True)})
    nb = {"cells": nb_cells, "nbformat": 4, "nbformat_minor": 5,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}}
    with open(path, "w") as f: json.dump(nb, f, indent=1)
    print("wrote", path, f"({len(nb_cells)} cells)")
