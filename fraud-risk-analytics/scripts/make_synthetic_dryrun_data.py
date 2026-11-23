"""DRY-RUN ONLY: writes a small SYNTHETIC file shaped like creditcard.csv (Time, V1..V28, Amount, Class).

Purpose: lets you test that the whole pipeline runs end to end before the real Kaggle file is in
place. The numbers it produces are meaningless for analysis - NEVER report findings from it.
Usage: python scripts/make_synthetic_dryrun_data.py out.csv [rows]
"""
import sys
import numpy as np
import pandas as pd

out = sys.argv[1] if len(sys.argv) > 1 else "synthetic_creditcard.csv"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 30000
rng = np.random.RandomState(7)
# daily cycle: fewer transactions overnight
hour_w = np.array([2, 1, 1, 1, 1, 2, 3, 5, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 6, 6, 5, 4, 3], float)
hours = rng.choice(48, size=n, p=np.tile(hour_w, 2) / np.tile(hour_w, 2).sum())
time = (hours * 3600 + rng.randint(0, 3600, n)).astype(float)
# a few latent groups so K-Means finds structure
group = rng.randint(0, 6, n)
centers = rng.normal(0, 2.0, (6, 28))
V = centers[group] + rng.normal(0, 1.0, (n, 28))
is_fraud = (rng.rand(n) < 0.006).astype(int)
V[is_fraud == 1, :6] += rng.normal(-2.5, 1.0, (is_fraud.sum(), 6))
V[is_fraud == 1, 10] += 3.0
amount = np.round(np.exp(rng.normal(3.3, 1.4, n)), 2)
amount[is_fraud == 1] = np.round(np.exp(rng.normal(3.6, 1.8, is_fraud.sum())), 2)
df = pd.DataFrame(V, columns=[f"V{i}" for i in range(1, 29)])
df.insert(0, "Time", time)
df["Amount"] = amount
df["Class"] = is_fraud
df = df.sort_values("Time").reset_index(drop=True)
dups = df.sample(int(n * 0.01), random_state=1)          # a few exact duplicates, like the real file
df = pd.concat([df, dups]).sort_values("Time").reset_index(drop=True)
df.to_csv(out, index=False)
print(f"wrote {out}: {len(df):,} rows, {int(df.Class.sum())} fraud (SYNTHETIC - dry run only)")
