"""The 69 daily features (daily guide section 4) + targets.

Input per coin: daily DataFrame sorted by date with columns
  date, open, high, low, close, volume, quote_volume, count,
  taker_buy_base, taker_buy_quote, pair
Output rows: one per coin-day with the 69 features, y_high, y_close.
Missing history stays missing (LightGBM handles it natively); rolling
windows use min_periods of about half the window.
"""
from __future__ import annotations
import numpy as np, pandas as pd

DCOLS = ["r1","r2","r3","r5","r7","r14","r30","r45","r60","r90",
         "ido","range","hpc","gap","hos","range_ratio","ma20r","ma50r",
         "green_streak","red_streak",
         "pump_decay14","p20_7","p20_30","p20_90","p10_30","p10_90",
         "dsince20","dsince20_3d","dsince10","p20_rate_all","p20_rate_180",
         "p70_rate_180","hpc_max_30","hpc_max_90","p20_cnt_180",
         "vr3","vr20","vr60","qvr20","cr20","logqv","tbr","tbr3","tbr_delta",
         "std14","std30","atr14",
         "dh30","pos30","dh90","pos90",
         "age","age14","age30","dow",
         "med_r1","breadth10","pump_cnt","mkt_qvol","mkt_qvol_chg",
         "btc_r1","btc_r7","btc_r30","btc_vr",
         "rank_vr","rank_r1","rank_r14","rank_qv","rank_hpc"]
assert len(DCOLS) == 69


def _streaks(ret: pd.Series):
    """Consecutive up / down closes."""
    up = (ret > 0).astype(int)
    down = (ret < 0).astype(int)
    def run(flags):
        out, cur = np.zeros(len(flags), dtype=float), 0
        for i, f in enumerate(flags):
            cur = cur + 1 if f else 0
            out[i] = cur
        return out
    return run(up.values), run(down.values)


def coin_features(g: pd.DataFrame) -> pd.DataFrame:
    """69 features for one coin (market + rank columns added later, all-NaN here)."""
    g = g.sort_values("date").reset_index(drop=True)
    c, o, h, l = g.close, g.open, g.high, g.low
    pc = c.shift(1)
    ret = c / pc - 1
    f = pd.DataFrame(index=g.index)
    for n in [1, 2, 3, 5, 7, 14, 30, 45, 60, 90]:
        f[f"r{n}"] = c / c.shift(n) - 1
    f["ido"] = c / o - 1
    f["range"] = (h - l) / c
    f["hpc"] = h / pc - 1
    f["gap"] = o / pc - 1
    f["hos"] = h / o - 1
    rng = (h - l) / c
    f["range_ratio"] = rng / rng.shift(1).rolling(14, min_periods=7).mean()
    f["ma20r"] = c / c.rolling(20, min_periods=10).mean() - 1
    f["ma50r"] = c / c.rolling(50, min_periods=25).mean() - 1
    gs, rs = _streaks(ret)
    f["green_streak"], f["red_streak"] = gs, rs

    pump = (f["hpc"] >= 0.20).astype(float)
    half = (f["hpc"] >= 0.10).astype(float)
    big70 = (f["hpc"] >= 0.70).astype(float)
    # decayed pump memory over last 14 days, normalized by window weight sum
    w = 0.794 ** np.arange(14)
    f["pump_decay14"] = pump.rolling(14, min_periods=1).apply(
        lambda x: float(np.dot(x, w[-len(x):])) / float(w[-len(x):].sum()), raw=True)
    f["p20_7"] = pump.rolling(7, min_periods=4).sum()
    f["p20_30"] = pump.rolling(30, min_periods=15).sum()
    f["p20_90"] = pump.rolling(90, min_periods=45).sum()
    f["p10_30"] = half.rolling(30, min_periods=15).sum()
    f["p10_90"] = half.rolling(90, min_periods=45).sum()
    # days since last pump / half-pump
    last20 = np.full(len(g), 999.0)
    last10 = np.full(len(g), 999.0)
    a20, a10 = -1, -1
    pv, hv = pump.values, half.values
    for i in range(len(g)):
        if pv[i] == 1:
            a20 = i
        if hv[i] == 1:
            a10 = i
        last20[i] = i - a20 if a20 >= 0 else 999
        last10[i] = i - a10 if a10 >= 0 else 999
    f["dsince20"] = last20
    f["dsince20_3d"] = (np.minimum(last20, 3) <= 3) & (last20 < 999)
    f["dsince20_3d"] = f["dsince20_3d"].astype(float)
    f["dsince10"] = last10
    f["p20_rate_all"] = pump.expanding(min_periods=1).mean()
    f["p20_rate_180"] = pump.rolling(180, min_periods=90).mean()
    f["p70_rate_180"] = big70.rolling(180, min_periods=90).mean()
    f["hpc_max_30"] = f["hpc"].rolling(30, min_periods=15).max()
    f["hpc_max_90"] = f["hpc"].rolling(90, min_periods=45).max()
    f["p20_cnt_180"] = pump.rolling(180, min_periods=90).sum()

    vol, qv, cnt = g.volume, g.quote_volume, g["count"]
    f["vr3"] = vol / vol.shift(1).rolling(3, min_periods=2).mean()
    f["vr20"] = vol / vol.shift(1).rolling(20, min_periods=10).mean()
    f["vr60"] = vol / vol.shift(1).rolling(60, min_periods=30).mean()
    f["qvr20"] = qv / qv.shift(1).rolling(20, min_periods=10).mean()
    f["cr20"] = cnt / cnt.shift(1).rolling(20, min_periods=10).mean()
    f["logqv"] = np.log10(qv.where(qv > 0))
    tbr = g.taker_buy_quote / qv.where(qv > 0)
    f["tbr"] = tbr
    f["tbr3"] = tbr.rolling(3, min_periods=2).mean()
    f["tbr_delta"] = tbr - tbr.rolling(14, min_periods=7).mean()

    r = ret
    f["std14"] = r.rolling(14, min_periods=7).std()
    f["std30"] = r.rolling(30, min_periods=15).std()
    tr = pd.concat([(h - l), (h - pc).abs(), (pc - l).abs()], axis=1).max(axis=1)
    f["atr14"] = tr.rolling(14, min_periods=7).mean() / c

    hh30 = h.rolling(30, min_periods=15).max(); ll30 = l.rolling(30, min_periods=15).min()
    hh90 = h.rolling(90, min_periods=45).max(); ll90 = l.rolling(90, min_periods=45).min()
    f["dh30"] = c / hh30 - 1
    f["pos30"] = (c - ll30) / (hh30 - ll30)
    f["dh90"] = c / hh90 - 1
    f["pos90"] = (c - ll90) / (hh90 - ll90)

    first = g.date.iloc[0]
    if first <= pd.Timestamp("2019-07-05"):
        age = pd.Series(999.0, index=g.index)
    else:
        age = (g.date - first).dt.days.astype(float)
    f["age"] = age
    f["age14"] = (age <= 14).astype(float).where(age < 999, 0.0)
    f["age30"] = (age <= 30).astype(float).where(age < 999, 0.0)
    f["dow"] = g.date.dt.dayofweek.astype(float)

    f["y_high"] = g.high.shift(-1) / c - 1
    f["y_close"] = c.shift(-1) / c - 1
    f["date"] = g.date
    f["coin"] = g.coin
    num = [col for col in f.columns if col not in ("date", "coin")]
    f[num] = f[num].astype("float32")
    return f


def add_market_and_ranks(df: pd.DataFrame, btc: pd.DataFrame) -> pd.DataFrame:
    """Cross-coin features (same for all coins that day) + percentile ranks."""
    day = df.groupby("date")
    df["med_r1"] = day["r1"].transform("median")
    df["breadth10"] = day["r1"].transform(lambda x: (x >= 0.10).mean())
    df["pump_cnt"] = day["hpc"].transform(lambda x: (x >= 0.20).sum())
    df["mkt_qvol"] = day["logqv"].transform("mean")
    mq = df.groupby("date")["mkt_qvol"].first().sort_index()
    df["mkt_qvol_chg"] = df.date.map(mq.diff())
    b = btc.set_index("date").sort_index()
    bc, bv = b.close, b.volume
    df["btc_r1"] = df.date.map(bc / bc.shift(1) - 1)
    df["btc_r7"] = df.date.map(bc / bc.shift(7) - 1)
    df["btc_r30"] = df.date.map(bc / bc.shift(30) - 1)
    df["btc_vr"] = df.date.map(bv / bv.shift(1).rolling(20, min_periods=10).mean())

    for name, col in [("rank_vr", "vr20"), ("rank_r1", "r1"), ("rank_r14", "r14"),
                      ("rank_qv", "logqv"), ("rank_hpc", "hpc")]:
        df[name] = day[col].rank(pct=True)
    return df


def build_daily_dataset(candles: dict, coins_meta: pd.DataFrame | None = None) -> pd.DataFrame:
    """candles: {coin: df(date, open, high, low, close, volume, quote_volume,
    count, taker_buy_base, taker_buy_quote)}. Returns feature rows 2020+."""
    parts = []
    btc = candles.get("BTC")
    for coin, g in candles.items():
        if coin == "BTC":
            continue
        g = g.copy()
        g["coin"] = coin
        parts.append(coin_features(g))
    btc = btc.copy() if btc is not None else None
    if btc is not None:
        btc["coin"] = "BTC"
        parts.append(coin_features(btc))
    df = pd.concat(parts, ignore_index=True)
    del parts
    if btc is None:
        raise RuntimeError("BTC series missing")
    df = add_market_and_ranks(df, btc)
    df = df[df.date >= "2020-01-01"].copy()
    df["pump_high"] = (df.y_high >= 0.20).astype(float)
    return df.reset_index(drop=True)
