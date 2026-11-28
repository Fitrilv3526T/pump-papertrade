"""Fresh-server hourly pool rebuild from the 1h archive (data.binance.vision).

Only needed when the bundled $PT_ROOT/data/pool_parts is NOT available.
Downloads 1h monthly zips for every winning pair (same pair overlay as the
daily universe) from 2022-06 onward, computes the 36 hourly features, labels
y_h24, merges the 69 daily features (d_) from the closed day D-1, keeps
every-4th-hour labeled rows, and writes data/pool_parts/{YYYY-MM}.parquet
months 2022-07 .. now. Takes 1-2 hours on a small VPS (36k zips).

Requires the daily bootstrap to be done first (universe.json + daily_feats.parquet).
"""
from __future__ import annotations
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pumpengine import binance_io as bio, universe as uni
from pumpengine import daily_features as dfx, hourly_features as hfx, state as st

START = "2022-06"   # warm-up; labeled rows start 2022-07


def main():
    ROOT = st.ROOT
    STATE = st.STATE
    universe = json.load(open(os.path.join(STATE, "universe.json")))
    dfeats = pd.read_parquet(os.path.join(STATE, "daily_feats.parquet"))
    dfeats["date"] = pd.to_datetime(dfeats["date"])
    DCOLS = dfx.DCOLS
    dvals = dfeats.set_index(["coin", "date"])[DCOLS]
    dmap = {}
    for (c, d), v in zip(dvals.index, dvals.values):
        dmap[(c, d)] = v.astype(np.float32)

    jobs = []
    for coin, months in universe.items():
        for ym, pair in months.items():
            if ym >= START:
                jobs.append((coin, pair, ym))
    print(f"downloading {len(jobs):,} hourly zips...", flush=True)
    raw = {}

    def job(item):
        coin, pair, ym = item
        return item, bio.fetch_zip_candles(pair, "1h", ym)

    n = [0]
    with ThreadPoolExecutor(max_workers=24) as ex:
        for item, df in ex.map(job, jobs):
            n[0] += 1
            if n[0] % 5000 == 0:
                print(f"  {n[0]:,}/{len(jobs):,}", flush=True)
            if df is not None and len(df):
                raw[item] = df
    print(f"got {len(raw):,} zips", flush=True)

    # group zips by month -> coin frames
    by_month = {}
    for (coin, pair, ym), df in raw.items():
        nn = bio.normalize(df)
        if len(nn):
            by_month.setdefault(ym, []).append((coin, nn))

    os.makedirs(os.path.join(ROOT, "data", "pool_parts"), exist_ok=True)
    carry = {}     # coin -> tail candles for rolling lookback across months
    months = sorted(by_month)
    for mi, m in enumerate(months):
        t0 = time.time()
        frames = []
        for coin, nn in by_month[m]:
            g = nn.sort_values("ts")
            prev = carry.get(coin)
            if prev is not None:
                g = pd.concat([prev.tail(400), g], ignore_index=True)
                g = g.drop_duplicates("ts", keep="last")
            frames.append((coin, g))
        # labels per the hourly guide: y_h24 = max high of candles T..T+23 /
        # close(T-1h) - 1 ; y_close24 = close(T+23) / close(T-1h) - 1
        rows = []
        for coin, g in frames:
            g = g.reset_index(drop=True)
            hi24 = g.high.rolling(24, min_periods=1).max().shift(-23)
            y_h24 = hi24 / g.close.shift(1) - 1
            f = hfx.coin_hourly(g)
            f["coin"] = coin
            f["y_h24"] = y_h24
            f["y_close24"] = g.close.shift(-23) / g.close.shift(1) - 1
            rows.append(f)
            carry[coin] = g.tail(400)
        F = pd.concat(rows, ignore_index=True)
        F = hfx.add_market(F)
        # d_ join from day D-1
        ds = (pd.to_datetime(F.ts, unit="ms").dt.normalize() - pd.Timedelta(days=1))
        arr = np.full((len(F), 69), np.nan, dtype=np.float32)
        for i, (c, d) in enumerate(zip(F.coin.tolist(), ds.tolist())):
            v = dmap.get((c, d))
            if v is not None:
                arr[i] = v
        D = pd.DataFrame(arr, columns=["d_" + c for c in DCOLS], index=F.index)
        F = pd.concat([F, D], axis=1)
        # every-4th-hour labeled training rows
        sel = F[(F.ts.dt.hour % 4 == 0) & F.y_h24.notna()].copy()
        cols = ["ts"] + hfx.HFEATS + list(D.columns) + ["y_h24"]
        sel[cols].to_parquet(os.path.join(ROOT, "data", "pool_parts", f"{m}.parquet"))
        print(f"{m}: {len(sel):,} pool rows ({time.time()-t0:.0f}s)", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
