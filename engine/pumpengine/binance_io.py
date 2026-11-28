"""Binance public data I/O: archive zips (data.binance.vision) + live REST API.

No API keys, no signing. Two sources:
  ARCHIVE (history):  https://data.binance.vision/data/spot/monthly/klines/{PAIR}/1d/{PAIR}-1d-{YYYY-MM}.zip
  LIVE   (fresh):     https://api.binance.com/api/v3/klines?symbol=&interval=1d|1h&limit=
"""
from __future__ import annotations
import io, time, zipfile, requests
import pandas as pd

S3_LIST = ("https://s3.ap-northeast-1.amazonaws.com/data.binance.vision"
           "?list-type=2&delimiter=/&prefix=data/spot/monthly/klines/&max-keys=1000")
ARCHIVE = "https://data.binance.vision/data/spot/monthly/klines/{pair}/{iv}/{pair}-{iv}-{ym}.zip"
REST_K = "https://api.binance.com/api/v3/klines"
REST_PRICE = "https://api.binance.com/api/v3/ticker/price"

CSV_COLS = ["open_time", "open", "high", "low", "close", "volume",
            "close_time", "quote_volume", "count", "taker_buy_base",
            "taker_buy_quote", "ignore"]


def _get(url: str, tries: int = 4, timeout: int = 40):
    for i in range(tries):
        try:
            r = requests.get(url, timeout=timeout)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
            time.sleep(1.5 * (i + 1))
        except requests.RequestException:
            time.sleep(1.5 * (i + 1))
    return None


def list_all_symbols() -> list:
    """List every spot pair that ever existed (continuation-token pagination)."""
    import re
    out, token = [], None
    while True:
        url = S3_LIST
        if token:
            url += f"&continuation-token={requests.utils.quote(token)}"
        r = _get(url)
        if r is None:
            break
        xml = r.text
        out += re.findall(r"<Prefix>data/spot/monthly/klines/([^<]+)/</Prefix>", xml)
        mt = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", xml)
        if not mt:
            break
        token = mt.group(1)
    return out


def list_pair_months(pair: str, interval: str = "1d") -> list:
    """Available YYYY-MM months for a pair's archive zips (reveals listing window)."""
    import re
    url = ("https://s3.ap-northeast-1.amazonaws.com/data.binance.vision"
           f"?list-type=2&prefix=data/spot/monthly/klines/{pair}/{interval}/&max-keys=1000")
    r = _get(url)
    if r is None:
        return []
    months = []
    for k in re.findall(r"<Key>data/spot/monthly/klines/[^<]+</Key>", r.text):
        key = k.split(f"/{interval}/")[1].split(".zip")[0]   # PAIR-1d-2026-10
        parts = key.split("-")
        ym = parts[-2] + "-" + parts[-1]                    # 2026-10
        months.append(ym)
    return months


def fetch_zip_candles(pair: str, interval: str, ym: str):
    """One monthly archive zip -> candles frame (raw, uncleaned)."""
    url = ARCHIVE.format(pair=pair, iv=interval, ym=ym)
    r = _get(url)
    if r is None:
        return None
    try:
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        raw = zf.read(zf.namelist()[0])
    except Exception:
        return None
    df = pd.read_csv(io.BytesIO(raw), names=CSV_COLS, header=None)
    if df.empty:
        return None
    if str(df.iloc[0].open_time) == "open_time":  # some files carry a header line
        df = df.iloc[1:]
    return df


def fetch_rest_klines(pair: str, interval: str, limit: int = 200, end_time=None):
    """Fresh candles from the public REST API (no key)."""
    params = {"symbol": pair, "interval": interval, "limit": limit}
    if end_time:
        params["endTime"] = end_time
    r = _get(REST_K + "?" + "&".join(f"{k}={v}" for k, v in params.items()), tries=5)
    if r is None:
        return pd.DataFrame(columns=CSV_COLS)
    rows = r.json()
    if not rows:
        return pd.DataFrame(columns=CSV_COLS)
    return pd.DataFrame(rows, columns=CSV_COLS)


def fetch_all_prices() -> dict:
    r = _get(REST_PRICE, timeout=30)
    if r is None:
        return {}
    return {d["symbol"]: float(d["price"]) for d in r.json()}


def fetch_klines_many(pairs: dict, interval: str, limit: int = 220, workers: int = 12) -> dict:
    """Parallel REST kline fetch for {coin: pair}. Returns {coin: normalized df}."""
    from concurrent.futures import ThreadPoolExecutor
    out = {}

    def job(item):
        coin, pair = item
        df = fetch_rest_klines(pair, interval, limit=limit)
        return coin, normalize(df)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for coin, n in ex.map(job, list(pairs.items())):
            out[coin] = n
    return out


def normalize(df) -> "pd.DataFrame":
    """Archive/REST frame -> clean candles: ts(ms), open, high, low, close,
    volume, quote_volume, count, taker_buy_base, taker_buy_quote."""
    empty = pd.DataFrame(columns=["ts", "open", "high", "low", "close", "volume",
                                  "quote_volume", "count", "taker_buy_base", "taker_buy_quote"])
    if df is None or len(df) == 0:
        return empty
    d = pd.DataFrame({
        "ts": pd.to_numeric(df.open_time, errors="coerce"),
        "open": pd.to_numeric(df.open, errors="coerce"),
        "high": pd.to_numeric(df.high, errors="coerce"),
        "low": pd.to_numeric(df.low, errors="coerce"),
        "close": pd.to_numeric(df.close, errors="coerce"),
        "volume": pd.to_numeric(df.volume, errors="coerce"),
        "quote_volume": pd.to_numeric(df.quote_volume, errors="coerce"),
        "count": pd.to_numeric(df["count"], errors="coerce"),
        "taker_buy_base": pd.to_numeric(df.taker_buy_base, errors="coerce"),
        "taker_buy_quote": pd.to_numeric(df.taker_buy_quote, errors="coerce"),
    }).dropna(subset=["open", "high", "low", "close"])
    if d.empty:
        return empty
    d.loc[d.ts > 10**14, "ts"] = d.ts // 1000  # microseconds (2025+ files) -> ms
    d["ts"] = d.ts.astype("int64")
    d = d[(d.open > 0) & (d.high > 0) & (d.low > 0) & (d.close > 0)]
    return d
