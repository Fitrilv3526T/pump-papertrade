"""One-time hourly bootstrap: train the live hourly model.

Source A (preferred): the bundled training pool at $PT_ROOT/data/pool_parts
  (53 monthly files, every-4th-hour rows, 105 features + y_h24 label —
   exactly the pool the walk-forward test used).
Source B (fresh server, no bundle): run engine/bootstrap_hourly_full.py
  first to rebuild pool_parts from the 1h archive.

Model: LightGBM, 105 features, walk-forward protocol for the current month
(pool rows before month start; last 45 days early-stop holdout; cap 400).
Output: engine/state/model_hourly.txt
"""
from __future__ import annotations
import glob, json, os, sys, time
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pumpengine import models as mdl, state as st
from pumpengine.hourly_features import HFEATS
from pumpengine.daily_features import DCOLS
FEATURES = HFEATS + ["d_" + c for c in DCOLS]
assert len(FEATURES) == 105
CAP_ROWS = 1_600_000   # memory-safe tail cap (guide's own cap was 2.2M on bigger RAM)


def main():
    t0 = time.time()
    ROOT = st.ROOT
    pool_dir = os.path.join(ROOT, "data", "pool_parts")
    parts = sorted(glob.glob(os.path.join(pool_dir, "*.parquet")))
    if not parts:
        print(f"ERROR: no pool_parts at {pool_dir}.")
        print("Copy the bundled pool_parts folder there, or run "
              "engine/bootstrap_hourly_full.py to rebuild it from the archive.")
        sys.exit(1)
    month_now = pd.Timestamp.now(tz="UTC").strftime("%Y-%m")
    xs, ys, tss = [], [], []
    total = 0
    for p in parts:
        m = os.path.basename(p).split(".")[0]
        if m >= month_now:          # protocol: train only on months before M
            continue
        h = pd.read_parquet(p, columns=["ts"] + FEATURES + ["y_h24"])
        total += len(h)
        xs.append(h[FEATURES].values.astype(np.float32))
        ys.append((h.y_h24.values >= 0.20).astype(np.float32))
        tss.append(h.ts.values.astype("datetime64[ns]"))
        del h
    X = np.concatenate(xs); y = np.concatenate(ys); ts = np.concatenate(tss)
    del xs, ys, tss
    n_all = len(X)
    if n_all > CAP_ROWS:
        X, y, ts = X[-CAP_ROWS:], y[-CAP_ROWS:], ts[-CAP_ROWS:]
    print(f"pool: {len(X):,} rows from "
          f"{sum(1 for p in parts if os.path.basename(p).split('.')[0] < month_now)} months "
          f"({total:,} total, cap {CAP_ROWS:,}), pos {int(y.sum()):,}", flush=True)

    # early-stop holdout: last 45 days of the pool
    es = ts >= (ts.max() - np.timedelta64(45, "D"))
    Xtr, ytr = X[~es], y[~es]
    import lightgbm as lgb
    p = dict(mdl.PARAMS); p["num_threads"] = 4
    dtr = lgb.Dataset(Xtr, ytr)
    des = lgb.Dataset(X[es], y[es], reference=dtr)
    t1 = time.time()
    m = lgb.train(p, dtr, num_boost_round=400, valid_sets=[des],
                  callbacks=[lgb.early_stopping(100, verbose=False)])
    info = dict(best_iteration=int(m.best_iteration),
                train_rows=int((~es).sum()), es_rows=int(es.sum()),
                es_pos=float(y[es].sum()), train_seconds=round(time.time() - t1, 1))
    m.save_model(os.path.join(st.STATE, "model_hourly.txt"))
    json.dump(info, open(os.path.join(st.STATE, "model_hourly_info.json"), "w"))
    print(f"model: {info}", flush=True)
    st.log(f"hourly bootstrap: pool {len(X):,} rows (of {n_all:,}), "
           f"model {info['best_iteration']} trees in {info['train_seconds']}s")
    print(f"DONE in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
