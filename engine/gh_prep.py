"""GitHub-Actions fallback helper: restore engine state before a tick.

On ephemeral Actions runners, the durable state lives on the gh-pages branch
(public/data/*.json — the same files the site reads). This script:
  1. copies state.json / trades.json into engine/state/ (engine truth),
  2. installs the shipped model + universe assets from engine/assets/
     into engine/state/ if missing,
  3. (optional --coldstart) pre-builds the candle caches via REST so the
     tick's feature lookups work on a fresh runner.
"""
from __future__ import annotations
import json, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pumpengine import state as st, binance_io as bio, universe as uni

ROOT = st.ROOT


def restore_state():
    OUT, STATE = st.OUT, st.STATE
    os.makedirs(STATE, exist_ok=True)
    for name in ("state.json", "trades.json"):
        src, dst = os.path.join(OUT, name), os.path.join(STATE, name)
        if os.path.exists(src) and not os.path.exists(dst):
            shutil.copy(src, dst)
            print(f"restored {name} from gh-pages data")
    # shipped assets: models + universe + feature list
    assets = os.path.join(ROOT, "engine", "assets")
    if os.path.isdir(assets):
        for f in os.listdir(assets):
            dst = os.path.join(STATE, f)
            if not os.path.exists(dst):
                shutil.copy(os.path.join(assets, f), dst)
                print(f"installed asset {f}")
    # features_daily_list.json for the pool path
    src = os.path.join(ROOT, "data", "features_daily_list.json")
    if os.path.exists(src):
        os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)


def coldstart():
    """Build candle caches from REST so a fresh runner can score."""
    universe = json.load(open(os.path.join(st.STATE, "universe.json")))
    ym = __import__("pandas").Timestamp.now(tz="UTC").strftime("%Y-%m")
    pairs = uni.active_pairs(universe, ym)
    import pandas as pd
    print(f"coldstart: fetching 1d klines for {len(pairs)} pairs (limit 400)...")
    got = bio.fetch_klines_many(pairs, "1d", limit=400, workers=12)
    rows = []
    for coin, n in got.items():
        if len(n):
            n = n.copy()
            n["coin"] = coin
            n["date"] = pd.to_datetime(n.ts, unit="ms").dt.normalize()
            rows.append(n)
    if rows:
        dc = pd.concat(rows, ignore_index=True)
        dc = dc.drop_duplicates(["coin", "date"], keep="last").sort_values(["coin", "date"])
        dc = dc[["coin", "date", "ts", "open", "high", "low", "close", "volume",
                 "quote_volume", "count", "taker_buy_base", "taker_buy_quote"]]
        st.save_candles("dcandles.parquet", dc)
        print(f"coldstart: daily cache {len(dc):,} coin-days")
    print(f"coldstart: fetching 1h klines for {len(pairs)} pairs (limit 220)...")
    got = bio.fetch_klines_many(pairs, "1h", limit=220, workers=12)
    rows = []
    for coin, n in got.items():
        if len(n):
            n = n.copy()
            n["coin"] = coin
            rows.append(n)
    if rows:
        hc = pd.concat(rows, ignore_index=True)
        hc = hc.drop_duplicates(["coin", "ts"], keep="last").sort_values(["coin", "ts"])
        st.save_candles("hcandles.parquet", hc)
        print(f"coldstart: hourly cache {len(hc):,} candles")


if __name__ == "__main__":
    restore_state()
    if "--coldstart" in sys.argv:
        coldstart()
    print("gh prep done")
