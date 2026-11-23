"""Minimal SMOTE + leak-free resampling pipeline (fallback when imbalanced-learn is missing).

If `pip install imbalanced-learn` works on your machine, the notebooks use the official library
automatically. This module is imported only when that import fails.

Behaviour matches standard SMOTE: each synthetic fraud row is an interpolation between a real
fraud row and one of its k nearest fraud neighbours. Resampling happens ONLY inside fit(), never
at predict time, which is what keeps cross-validation leak-free.
"""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.neighbors import NearestNeighbors


class SMOTE(BaseEstimator):
    def __init__(self, sampling_strategy=0.10, k_neighbors=5, random_state=None):
        self.sampling_strategy = sampling_strategy
        self.k_neighbors = k_neighbors
        self.random_state = random_state

    def fit_resample(self, X, y):
        is_df = isinstance(X, pd.DataFrame)
        cols = X.columns if is_df else None
        Xa = np.asarray(X, dtype="float64")
        ya = np.asarray(y)
        rng = np.random.RandomState(self.random_state)
        classes, counts = np.unique(ya, return_counts=True)
        mino = classes[np.argmin(counts)]
        n_maj, n_min = counts.max(), counts.min()
        n_new = int(self.sampling_strategy * n_maj) - n_min
        if n_new <= 0:
            return X, y
        Xmin = Xa[ya == mino]
        k = min(self.k_neighbors, len(Xmin) - 1)
        nn = NearestNeighbors(n_neighbors=k + 1).fit(Xmin)
        neigh = nn.kneighbors(Xmin, return_distance=False)[:, 1:]
        base = rng.randint(0, len(Xmin), n_new)
        pick = neigh[base, rng.randint(0, k, n_new)]
        lam = rng.rand(n_new, 1)
        synth = Xmin[base] + lam * (Xmin[pick] - Xmin[base])
        X_res = np.vstack([Xa, synth])
        y_res = np.concatenate([ya, np.full(n_new, mino, dtype=ya.dtype)])
        if is_df:
            return pd.DataFrame(X_res, columns=cols), pd.Series(y_res, name=getattr(y, "name", None))
        return X_res, y_res


class Pipeline(ClassifierMixin, BaseEstimator):
    """preprocess -> SMOTE -> model. SMOTE runs during fit only (never when predicting)."""

    def __init__(self, steps):
        self.steps = steps

    def fit(self, X, y):
        d = {n: clone(s) for n, s in self.steps}
        self.pre_, self.smote_, self.model_ = d["preprocess"], d["smote"], d["model"]
        Xt = self.pre_.fit_transform(X, y)
        Xr, yr = self.smote_.fit_resample(Xt, y)
        self.model_.fit(Xr, yr)
        self.classes_ = self.model_.classes_
        return self

    def predict_proba(self, X):
        return self.model_.predict_proba(self.pre_.transform(X))

    def predict(self, X):
        return self.model_.predict(self.pre_.transform(X))
