"""Run both notebooks top to bottom without Jupyter (a 'Restart & Run All' check).

Usage: python scripts/run_notebooks.py
If you have Jupyter you can instead run:  jupyter nbconvert --to notebook --execute notebooks/*.ipynb
Cells are executed in one shared namespace per notebook, with notebooks/ as working directory.
"""
import json, os, sys, time
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parents[1]
import pandas as pd
try:
    import pyarrow  # noqa: F401
except ImportError:      # last-resort shim so a machine without pyarrow can still run (pickle instead of parquet)
    pd.DataFrame.to_parquet = lambda self, path, **kw: self.to_pickle(str(path))
    pd.read_parquet = lambda path, **kw: pd.read_pickle(str(path))
    print("pyarrow not installed: using pickle shim for .parquet files (install pyarrow for real runs)")

os.chdir(ROOT / "notebooks")
for nb in ("01_data_preparation.ipynb", "02_risk_scoring.ipynb"):
    cells = json.loads(Path(nb).read_text(encoding="utf-8"))["cells"]
    ns = {"__name__": "__main__", "display": print}
    t0 = time.time()
    print(f"\n===== {nb} =====")
    for i, c in enumerate(cells):
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        try:
            exec(compile(src, f"{nb}[cell {i}]", "exec"), ns)
        except Exception:
            print(f"FAILED in {nb}, cell {i}:\n{src[:400]}")
            raise
    print(f"----- {nb} finished in {time.time() - t0:.0f}s")
