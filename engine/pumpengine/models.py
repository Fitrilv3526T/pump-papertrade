"""Model training/loading for both models, exactly per the guides.

Daily model: LightGBM binary classifier, 69 features, walk-forward protocol
(pool < month start, last 45 days early-stop holdout).
Hourly model: same params, 105 features, pool = bundled pool_parts
(every-4th-hour rows with d_ daily features merged).
"""
from __future__ import annotations
import os, time, json
import numpy as np, pandas as pd
import lightgbm as lgb

PARAMS = dict(objective="binary", metric="binary_logloss", learning_rate=0.03,
              num_leaves=96, min_data_in_leaf=80, feature_fraction=0.8,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, seed=42,
              verbose=-1)


def train(pool: pd.DataFrame, features: list, label: str, cap: int = 1500,
          es_days: float = 45.0, ts_col: str = "date", num_threads: int = 2):
    """Train with the guide's holdout protocol: last es_days of the pool are the
    early-stopping set; everything older is training data."""
    p = dict(PARAMS)
    p["num_threads"] = num_threads
    ts = pool[ts_col]
    if hasattr(ts.iloc[0], "date"):  # datetime-like
        cutoff = ts.max() - pd.Timedelta(days=es_days)
    else:
        cutoff = ts.max() - es_days * 86400_000
    es = ts >= cutoff
    X, y = pool[features].values.astype(np.float32), (pool[label] >= 0.20).values.astype(np.float32)
    dtr = lgb.Dataset(X[~es], y[~es])
    des = lgb.Dataset(X[es], y[es], reference=dtr)
    t0 = time.time()
    m = lgb.train(p, dtr, num_boost_round=cap, valid_sets=[des],
                  callbacks=[lgb.early_stopping(100, verbose=False)])
    info = dict(best_iteration=int(m.best_iteration),
                train_rows=int((~es).sum()), es_rows=int(es.sum()),
                es_pos=float(y[es].sum()), train_seconds=round(time.time() - t0, 1))
    return m, info


def load_model(path: str):
    return lgb.Booster(model_file=path)


def score_frame(model, df: pd.DataFrame, features: list) -> np.ndarray:
    return model.predict(df[features].values.astype(np.float32))
