"""Coin universe: every coin that ever traded on Binance spot.

Follows the daily guide appendix: split symbols into base/quote by the longest
matching quote suffix, drop USDT itself and leveraged-token products, and give
each coin its best pair per the priority USDT > USDC > FDUSD > TUSD > BUSD >
BTC > ETH > BNB > DOT > SOL > DOGE (per-month overlay: the highest-priority
pair that has that month's file wins that month).
"""
from __future__ import annotations
import json, os
import pandas as pd
from . import binance_io as bio

QUOTES = ["USDSOLD", "RLUSD", "USDT", "FDUSD", "USDC", "USD1", "TUSD", "BUSD",
          "USDP", "USDS", "EURI", "PYUSD", "XUSD", "BKRW", "BIDR", "IDRT",
          "BTC", "ETH", "BNB", "TRY", "EUR", "BRL", "ARS", "JPY", "GBP", "AUD",
          "DAI", "PLN", "RON", "ZAR", "UAH", "CZK", "XRP", "IDR", "KRW", "THB",
          "MXN", "GYEN", "VAI", "NGN", "RUB", "TRX", "PAX", "DOT", "SOL", "UST",
          "USD", "DOGE", "U", "AED", "BVND", "KZT", "COP"]
PAIR_PRIORITY = ["USDT", "USDC", "FDUSD", "TUSD", "BUSD", "BTC", "ETH", "BNB",
                 "DOT", "SOL", "DOGE"]
LEVERED_BASES = {"BTC", "ETH", "BNB", "ADA", "XRP", "DOT", "LINK", "LTC", "TRX",
                 "BCH", "EOS", "UNI", "XLM", "XTZ", "YFI", "SUSHI", "SXP",
                 "FIL", "AAVE", "1INCH"}
LEVERED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def _is_leveraged(base: str) -> bool:
    """BTCUP / BTCDOWN / BTCBULL ... and bare BULL/BEAR products."""
    if base in ("BULL", "BEAR"):
        return True
    return any(base.endswith(s) and base[:-len(s)] in LEVERED_BASES
               for s in LEVERED_SUFFIXES)

CONVERSION_PAIRS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "USDCUSDT", "FDUSDUSDT",
                    "TUSDUSDT", "BUSDUSDT", "DOTUSDT", "SOLUSDT", "DOGEUSDT"]
STABLE_QUOTES = {"USDC", "FDUSD", "TUSD", "BUSD", "USDT"}


def split_symbol(sym: str):
    """(base, quote) via longest matching quote suffix."""
    for q in sorted(QUOTES, key=len, reverse=True):
        if sym.endswith(q) and len(sym) > len(q):
            return sym[:-len(q)], q
    return None, None


def build_universe(state_dir: str, refresh: bool = False):
    """Discover symbols -> coin universe -> per-coin winning pair per month.

    Writes universe.json: {coin: {ym: pair}} and meta counts.
    """
    upath = os.path.join(state_dir, "universe.json")
    if os.path.exists(upath) and not refresh:
        return json.load(open(upath))

    symbols = bio.list_all_symbols()
    pairs = {}
    for s in symbols:
        base, quote = split_symbol(s)
        if base is None:
            continue
        if base == "USDT" or _is_leveraged(base):
            continue  # quote currency itself + leveraged token products
        pairs.setdefault(base, {})[quote] = s

    # per-coin month -> winning pair (priority overlay, like the guide's merge)
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(base, {q: quotes[q] for q in PAIR_PRIORITY if q in quotes})
            for base, quotes in pairs.items() if any(q in PAIR_PRIORITY for q in quotes)]

    def month_map(item):
        base, cand = item
        month_files = {}
        for q, pair in cand.items():
            for ym in bio.list_pair_months(pair, "1d"):
                if ym not in month_files:      # first priority wins
                    month_files[ym] = pair
        return base, month_files

    universe = {}
    with ThreadPoolExecutor(max_workers=16) as ex:
        for base, month_files in ex.map(month_map, jobs):
            if month_files:
                universe[base] = month_files

    json.dump(universe, open(upath, "w"))
    return universe


def active_pairs(universe: dict, ym: str):
    """Winning pairs active in month ym (or the latest before it)."""
    out = {}
    for coin, months in universe.items():
        best = None
        for m, pair in sorted(months.items()):
            if m <= ym:
                best = pair
        if best is not None:
            out[coin] = best
    return out


def conversion_series(state_dir: str, ym_now: str):
    """USDT price of each conversion quote (for non-USDT quoted pairs)."""
    path = os.path.join(state_dir, "conv_daily.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    frames = []
    for pair in CONVERSION_PAIRS:
        rows = []
        for ym in bio.list_pair_months(pair, "1d"):
            df = bio.fetch_zip_candles(pair, "1d", ym)
            if df is None:
                continue
            n = bio.normalize(df)
            if len(n):
                rows.append(n[["ts", "close"]])
        if rows:
            d = pd.concat(rows).drop_duplicates("ts", keep="last").sort_values("ts")
            frames.append(pd.DataFrame({"ts": d.ts.values, pair[:-4]: d.close.values}))
    base = pd.DataFrame({"ts": []})
    if frames:
        from functools import reduce
        base = reduce(lambda a, b: pd.merge(a, b, on="ts", how="outer"), frames).sort_values("ts")
    base.to_parquet(path)
    return base
