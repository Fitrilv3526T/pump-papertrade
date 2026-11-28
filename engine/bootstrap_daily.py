"""One-time daily bootstrap (disk-cached, resumable).

Phase A: download all winning (pair, month) 1d archive zips to
          engine/state/archives/ (skips files already on disk).
Phase B: build the full per-coin USDT-terms daily series from the zips
          + current-month REST candles -> engine/state/d candles.parquet
Phase C: compute the 69 features + labels, train the live daily model
          (walk-forward protocol for the current month) -> model_daily.txt

Run:  python3 engine/bootstrap_daily.py [--threads 16]
Re-run after any interruption: it resumes where it stopped.
"""
from __future__ import annotations
import json, os, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pumpengine import binance_io as bio, universe as uni
from pumpengine import daily_features as dfx, models as mdl, state as st
from pumpengine.universe import CONVERSION_PAIRS, STABLE_QUOTES

ROOT = st.ROOT
STATE = st.STATE
ARCH = os.path.join(STATE, "archives")
WARMUP_FROM = "2019-07"


def month_range(start_ym: str, end_ym: str):
    return [str(x) for x in pd.period_range(start_ym, end_ym, freq="M")]


def download_all(jobs, threads=16):
    """jobs: list of (pair, ym). Saves zips to ARCH; returns count downloaded."""
    os.makedirs(ARCH, exist_ok=True)
    todo = []
    for pair, ym in jobs:
        path = os.path.join(ARCH, f"{pair.replace('/', '_')}-{ym}.zip")
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            todo.append((pair, ym, path))
    print(f"  zips to fetch: {len(todo):,}/{len(jobs):,} (cached: {len(jobs)-len(todo):,})", flush=True)
    done = [0]

    def job(item):
        pair, ym, path = item
        url = bio.ARCHIVE.format(pair=pair, iv="1d", ym=ym)
        r = bio._get(url)
        if r is None:
            open(path, "w").close()      # mark as 404-tombstone
            return
        with open(path, "wb") as f:
            f.write(r.content)

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=threads) as ex:
        for _ in ex.map(job, todo):
            done[0] += 1
            if done[0] % 1000 == 0:
                print(f"  fetched {done[0]:,}/{len(todo):,} "
                      f"({done[0]/max(1, time.time()-t0):.0f}/s)", flush=True)
    return done[0]


def load_zip(path):
    try:
        zf = zipfile.ZipFile(path)
        raw = zf.read(zf.namelist()[0])
        return pd.read_csv(__import__("io").BytesIO(raw), names=bio.CSV_COLS, header=None)
    except Exception:
        return None


def main():
    t0 = time.time()
    threads = 16
    if "--threads" in sys.argv:
        threads = int(sys.argv[sys.argv.index("--threads") + 1])
    os.makedirs(STATE, exist_ok=True)

    # 1. universe (cached in universe.json)
    print("[1/6] discovering every coin ever traded...", flush=True)
    universe = uni.build_universe(STATE)
    n_coins = len(universe)
    all_months = sorted({ym for months in universe.values() for ym in months})
    last_ym = all_months[-1]
    print(f"  coins: {n_coins}, months: {all_months[0]}..{last_ym}", flush=True)

    # 2. download phase (resumable)
    print(f"[2/6] downloading zips (threads={threads})...", flush=True)
    jobs = []
    for coin, months in universe.items():
        for ym, pair in months.items():
            if ym >= WARMUP_FROM:
                jobs.append((pair, ym))
    for pair in CONVERSION_PAIRS:
        for ym in month_range(WARMUP_FROM, last_ym):
            jobs.append((pair, ym))
    download_all(jobs, threads)

    # 3. conversion series
    print("[3/6] conversion series for non-USDT quotes...", flush=True)
    conv = {}
    for pair in CONVERSION_PAIRS:
        frames = []
        for ym in month_range(WARMUP_FROM, last_ym):
            p = os.path.join(ARCH, f"{pair}-{ym}.zip")
            if not os.path.exists(p):
                continue
            df = load_zip(p)
            if df is None:
                continue
            n = bio.normalize(df)
            if len(n):
                frames.append(n)
        if frames:
            d = pd.concat(frames)
            d["date"] = pd.to_datetime(d.ts, unit="ms").dt.normalize()
            conv[pair[:-4]] = d.drop_duplicates("date").set_index("date")["close"]
    print(f"  conversions: {[k for k, v in conv.items() if v is not None]}", flush=True)

    # 4. per-coin daily series from disk zips (sequential, low memory)
    print("[4/6] building per-coin daily series...", flush=True)
    rows = []
    for coin, months in universe.items():
        frames = []
        for ym, pair in sorted(months.items()):
            if ym < WARMUP_FROM:
                continue
            p = os.path.join(ARCH, f"{pair}-{ym}.zip")
            if not os.path.exists(p) or os.path.getsize(p) == 0:
                continue
            n = bio.normalize(load_zip(p))
            if not len(n):
                continue
            n["date"] = pd.to_datetime(n.ts, unit="ms").dt.normalize()
            q = pair[len(coin):]  # quote = symbol minus base
            if q != "USDT":
                cs = conv.get(q)
                if cs is not None:
                    factor = n.date.map(cs)
                    for col in ("open", "high", "low", "close"):
                        n[col] = n[col] * factor
                    n["quote_volume"] = n["quote_volume"] * factor
                # stable quotes without a series convert at 1.0 (guide rule)
            frames.append(n)
        if frames:
            g = pd.concat(frames).drop_duplicates("date", keep="last").sort_values("date")
            g = g[(g.open > 0) & (g.high > 0) & (g.low > 0) & (g.close > 0)]
            if len(g):
                g["coin"] = coin
                rows.append(g)
    # current month via REST for active pairs
    now_ym = pd.Timestamp.now(tz="UTC").strftime("%Y-%m")
    active = uni.active_pairs(universe, now_ym)
    print(f"  current-month REST 1d for {len(active)} pairs...", flush=True)
    got = bio.fetch_klines_many(active, "1d", limit=40, workers=threads)
    for coin, n in got.items():
        if not len(n):
            continue
        n = n.copy()
        n["date"] = pd.to_datetime(n.ts, unit="ms").dt.normalize()
        n["coin"] = coin
        rows.append(n)
    dc = pd.concat(rows, ignore_index=True)
    dc = dc.drop_duplicates(["coin", "date"], keep="last").sort_values(["coin", "date"])
    dc = dc[["coin", "date", "ts", "open", "high", "low", "close", "volume",
              "quote_volume", "count", "taker_buy_base", "taker_buy_quote"]]
    st.save_candles("dcandles.parquet", dc)
    print(f"  coin-days: {len(dc):,} across {dc.coin.nunique()} coins "
          f"({dc.date.min().date()}..{dc.date.max().date()})", flush=True)
    del rows

    # 5. dataset (69 features + labels)
    print("[5/6] computing the 69 features + labels...", flush=True)
    candles = {c: g for c, g in dc.groupby("coin")}
    ds = dfx.build_daily_dataset(candles)
    ds.to_parquet(os.path.join(STATE, "daily_feats.parquet"))
    print(f"  rows: {len(ds):,}, pump days {ds.pump_high.mean()*100:.1f}%", flush=True)
    del candles

    # 6. live daily model (walk-forward protocol for the current month)
    print("[6/6] training the live daily model...", flush=True)
    month_start = pd.Timestamp(pd.Timestamp.now(tz="UTC").strftime("%Y-%m") + "-01")
    pool = ds[ds.date < month_start].copy()
    m, info = mdl.train(pool, dfx.DCOLS, "pump_high", cap=1500, ts_col="date", num_threads=4)
    m.save_model(os.path.join(STATE, "model_daily.txt"))
    json.dump(info, open(os.path.join(STATE, "model_daily_info.json"), "w"))
    print(f"  model: {info}", flush=True)
    st.log(f"daily bootstrap done in {time.time()-t0:.0f}s: "
           f"{len(dc):,} coin-days, {n_coins} coins, model {info['best_iteration']} trees")
    print(f"DONE in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
