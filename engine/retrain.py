"""Monthly retrain, run by the first tick of a new month (or manually).

1. Daily model: rebuild the dataset from the dcandles cache (full history),
   train with the walk-forward protocol for the new month.
2. Hourly model: extend the pool with the just-closed month built from the
   35-day hourly candle cache (+ d_ join), then retrain.

Run: python3 engine/retrain.py
"""
from __future__ import annotations
import glob, json, os, sys, time
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pumpengine import binance_io as bio, state as st, models as mdl
from pumpengine import daily_features as dfx, hourly_features as hfx

ROOT = st.ROOT
STATE = st.STATE


def retrain_daily():
    dc = st.load_candles("dcandles.parquet")
    if dc is None or not len(dc):
        raise RuntimeError("dcandles cache missing")
    candles = {c: g for c, g in dc.groupby("coin")}
    ds = dfx.build_daily_dataset(candles)
    ds.to_parquet(os.path.join(STATE, "daily_feats.parquet"))
    month_start = pd.Timestamp(pd.Timestamp.now(tz="UTC").strftime("%Y-%m") + "-01")
    pool = ds[ds.date < month_start].copy()
    m, info = mdl.train(pool, dfx.DCOLS, "pump_high", cap=1500, ts_col="date", num_threads=4)
    m.save_model(os.path.join(STATE, "model_daily.txt"))
    json.dump(info, open(os.path.join(STATE, "model_daily_info.json"), "w"))
    return info


def closed_month_pool_part(ym: str) -> int:
    """Build pool part for the closed month ym from the hourly cache."""
    hc = st.load_candles("hcandles.parquet")
    if hc is None or not len(hc):
        return 0
    start, end = pd.Timestamp(ym + "-01"), pd.Timestamp(ym + "-01") + pd.offsets.MonthEnd(0)
    ms, me = int(start.timestamp() * 1000), int(end.timestamp() * 1000) + 86399_000
    # month + 24h lookahead for labels
    hc = hc[(hc.ts >= ms) & (hc.ts <= me + 24 * 3600_000)]
    if not len(hc):
        return 0
    frames = []
    for coin, g in hc.groupby("coin"):
        g = g.sort_values("ts").reset_index(drop=True)
        hi24 = g.high.rolling(24, min_periods=1).max().shift(-23)
        f = hfx.coin_hourly(g)
        f["coin"] = coin
        f["y_h24"] = hi24 / g.close.shift(1) - 1
        f["y_close24"] = g.close.shift(-23) / g.close.shift(1) - 1
        frames.append(f)
    F = pd.concat(frames, ignore_index=True)
    F = hfx.add_market(F)
    # only rows inside the month (the +24h tail exists only for labels)
    F = F[(F.ts >= ms) & (F.ts <= me)]
    dpath = os.path.join(STATE, "daily_feats.parquet")
    D = pd.read_parquet(dpath)
    D["date"] = pd.to_datetime(D["date"])
    DCOLS = dfx.DCOLS
    ds = F.ts.dt.normalize() - pd.Timedelta(days=1)
    dvals = D.set_index(["coin", "date"])[DCOLS]
    dmap = {}
    for (c, d), v in zip(dvals.index, dvals.values):
        dmap[(c, d)] = v.astype(np.float32)
    arr = np.full((len(F), 69), np.nan, dtype=np.float32)
    for i, (c, d) in enumerate(zip(F.coin.tolist(), ds.tolist())):
        v = dmap.get((c, d))
        if v is not None:
            arr[i] = v
    Dd = pd.DataFrame(arr, columns=["d_" + c for c in DCOLS], index=F.index)
    F = pd.concat([F, Dd], axis=1)
    sel = F[(F.ts.dt.hour % 4 == 0) & F.y_h24.notna()].copy()
    cols = ["ts"] + hfx.HFEATS + list(Dd.columns) + ["y_h24", "y_close24"]
    pdir = os.path.join(ROOT, "data", "pool_parts")
    os.makedirs(pdir, exist_ok=True)
    sel[cols].to_parquet(os.path.join(pdir, f"{ym}.parquet"))
    return len(sel)


def retrain_hourly():
    from pumpengine.hourly_features import HFEATS
    from pumpengine.daily_features import DCOLS
    FEATURES = HFEATS + ["d_" + c for c in DCOLS]
    pool_dir = os.path.join(ROOT, "data", "pool_parts")
    month_now = pd.Timestamp.now(tz="UTC").strftime("%Y-%m")
    xs, ys, tss = [], [], []
    for p in sorted(glob.glob(os.path.join(pool_dir, "*.parquet"))):
        m = os.path.basename(p).split(".")[0]
        if m >= month_now:
            continue
        h = pd.read_parquet(p, columns=["ts"] + FEATURES + ["y_h24"])
        xs.append(h[FEATURES].values.astype(np.float32))
        ys.append((h.y_h24.values >= 0.20).astype(np.float32))
        tss.append(h.ts.values)
    X = np.concatenate(xs); y = np.concatenate(ys); ts = np.concatenate(tss)
    del xs, ys, tss
    if len(X) > 2_200_000:
        X, y, ts = X[-2_200_000:], y[-2_200_000:], ts[-2_200_000:]
    pool = pd.DataFrame(X, columns=FEATURES)
    pool["y_h24"] = y
    pool["date"] = ts.astype("datetime64[ns]")
    m, info = mdl.train(pool, FEATURES, "y_h24", cap=400, es_days=45.0,
                        ts_col="date", num_threads=4)
    m.save_model(os.path.join(STATE, "model_hourly.txt"))
    json.dump(info, open(os.path.join(STATE, "model_hourly_info.json"), "w"))
    return info, len(pool)


def main():
    t0 = time.time()
    closed = (pd.Timestamp.now(tz="UTC") - pd.offsets.MonthBegin(1)).strftime("%Y-%m")
    n = closed_month_pool_part(closed)
    st.log(f"retrain: built pool part {closed} with {n} rows")
    d = retrain_daily()
    h, pool_n = retrain_hourly()
    st.log(f"retrain done in {time.time()-t0:.0f}s: daily {d}, hourly pool {pool_n:,} rows")
    print("daily:", d)
    print("hourly:", h)


if __name__ == "__main__":
    main()
