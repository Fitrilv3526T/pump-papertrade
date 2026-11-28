"""The 36 hourly features (hourly guide section 4) computed from live 1h candles.

Row (coin, T): T is the open time of a candle; 'now' = end of candle T-1h.
All features use candles up to and including T-1h.
"""
from __future__ import annotations
import numpy as np, pandas as pd

HFEATS = ["r1","r3","r6","r12","r24","r48","r72",
          "vs_day_open","vs_prev_close_daily",
          "gap_high24","pos24","dist_low24","vs_high168",
          "vol1_ratio","vol3_ratio","trades_ratio","log_qvol24","log_trades24",
          "tb_ratio_1","tb_ratio_6","tb_ratio_24",
          "atr24","std24",
          "maxr1_3","maxr1_6","maxr1_24","up_streak",
          "wick6","near_high24","at_high24","data_gap24",
          "mkt_n","mkt_mean_r24","mkt_share_gt5","mkt_share_gt20","mkt_share_r1gt3"]
assert len(HFEATS) == 36


def coin_hourly(g: pd.DataFrame) -> pd.DataFrame:
    """36 features for one coin's hourly candles.
    g columns: ts (ms epoch), open, high, low, close, volume, quote_volume,
    count, taker_buy_base, taker_buy_quote. Sorted by ts."""
    g = g.sort_values("ts").reset_index(drop=True)
    c, o, h, l = g.close, g.open, g.high, g.low
    qv, n = g.quote_volume, g["count"]
    pc = c.shift(1)
    f = pd.DataFrame(index=g.index)
    r1 = c / pc - 1
    for n_ in [1, 3, 6, 12, 24, 48, 72]:
        f[f"r{n_}"] = c / c.shift(n_) - 1
    # anchors to the daily bar: T's UTC date and the previous day boundary
    d = pd.to_datetime(g.ts, unit="ms").dt
    day0 = d.normalize()
    day_open_ts = (day0.astype("int64") // 10**6).astype("int64")
    prev_close_ts = day_open_ts - 86400_000
    open_map = pd.Series(g.open.values, index=g.ts.values)
    close_map = pd.Series(c.values, index=g.ts.values)
    f["vs_day_open"] = [co / open_map.get(dt) - 1 if open_map.get(dt) is not None else np.nan
                        for co, dt in zip(c, day_open_ts)]
    f["vs_prev_close_daily"] = [co / close_map.get(dt) - 1 if close_map.get(dt) is not None else np.nan
                                for co, dt in zip(c, prev_close_ts)]
    hh24 = h.rolling(24, min_periods=12).max()
    ll24 = l.rolling(24, min_periods=12).min()
    f["gap_high24"] = c / hh24 - 1
    f["pos24"] = (c - ll24) / (hh24 - ll24)
    f["dist_low24"] = c / ll24 - 1
    f["vs_high168"] = c / h.rolling(168, min_periods=84).max() - 1
    m24 = qv.rolling(24, min_periods=12).mean()
    f["vol1_ratio"] = qv / m24
    f["vol3_ratio"] = qv.rolling(3, min_periods=2).sum() / (3 * m24)
    f["trades_ratio"] = n / n.rolling(24, min_periods=12).mean()
    f["log_qvol24"] = np.log10(qv.rolling(24, min_periods=12).sum())
    f["log_trades24"] = np.log10(n.rolling(24, min_periods=12).sum())
    f["tb_ratio_1"] = g.taker_buy_quote / qv.where(qv > 0)
    tbq6 = g.taker_buy_quote.rolling(6, min_periods=3).sum()
    qv6 = qv.rolling(6, min_periods=3).sum()
    f["tb_ratio_6"] = tbq6 / qv6.where(qv6 > 0)
    tbq24 = g.taker_buy_quote.rolling(24, min_periods=12).sum()
    qv24 = qv.rolling(24, min_periods=12).sum()
    f["tb_ratio_24"] = tbq24 / qv24.where(qv24 > 0)
    f["atr24"] = ((h - l) / c).rolling(24, min_periods=12).mean()
    f["std24"] = r1.rolling(24, min_periods=12).std()
    f["maxr1_3"] = r1.rolling(3, min_periods=2).max()
    f["maxr1_6"] = r1.rolling(6, min_periods=3).max()
    f["maxr1_24"] = r1.rolling(24, min_periods=12).max()
    up = (r1 > 0)
    streak, cur = np.zeros(len(g)), 0
    for i, v in enumerate(up.values):
        cur = cur + 1 if v else 0
        streak[i] = min(cur, 8)
    f["up_streak"] = streak
    wick = (h - pd.concat([o, c], axis=1).max(axis=1)) / c
    f["wick6"] = wick.rolling(6, min_periods=3).mean()
    f["near_high24"] = (c >= 0.997 * hh24).astype(float)
    f["at_high24"] = (h >= hh24).astype(float)
    present = pd.Series(1.0, index=g.index)
    f["data_gap24"] = 24 - present.rolling(24, min_periods=1).sum()
    f["ts"] = g.ts
    return f


def add_market(f: pd.DataFrame) -> pd.DataFrame:
    """5 cross-coin features per hour."""
    g = f.groupby("ts")
    f["mkt_n"] = g["coin"].transform("count")
    f["mkt_mean_r24"] = g["r24"].transform("mean")
    f["mkt_share_gt5"] = g["r24"].transform(lambda x: (x > 0.05).mean())
    f["mkt_share_gt20"] = g["r24"].transform(lambda x: (x > 0.20).mean())
    f["mkt_share_r1gt3"] = g["r1"].transform(lambda x: (x > 0.03).mean())
    return f
