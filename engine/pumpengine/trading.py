"""Paper trading engine: account, positions, fills.

The final strategy (from the fix phase, model_fix_summary.txt):
- Account starts at $2,000 (configurable).
- Daily picks: top-10 ranked with model score >= 0.20, coins alive
  (a candle within the last 48h; live proxy for the 'not dying' rule).
- Entry: at the 00:00 UTC daily close, 5% of equity per position.
- One limit sell at +5%; if not filled by 12:00 UTC, sell at that hour's close.
- 0.2% round-trip trading cost.
"""
from __future__ import annotations
import time
import numpy as np, pandas as pd
from . import state as st

COST = 0.002            # round-trip cost
TP = 0.05               # limit sell at +5%
ENTRY_UTC_HOUR = 0      # buy at the 00:00 UTC daily close
EXIT_UTC_HOUR = 12      # time exit: sell at the 12:00 UTC hour's close
POS_FRAC = 0.05         # 5% of equity per position
START_CASH = 2000.0


def new_account(cash: float = START_CASH) -> dict:
    return {"cash": cash, "start_cash": cash,
            "opened": time.time(), "equity_curve": []}


def mark_to_market(acct: dict, positions: list, prices: dict) -> float:
    v = acct["cash"]
    for p in positions:
        px = prices.get(p["pair"], p["entry_price"])
        v += p["qty"] * px
    return v


def open_position(acct: dict, coin, pair, entry_price, score, ts_ms, date_str) -> dict | None:
    equity = acct["cash"]  # all cash entries: positions always closed same day
    budget = equity * POS_FRAC
    if budget < 1 or not np.isfinite(entry_price) or entry_price <= 0:
        return None
    qty = budget * (1 - COST) / entry_price   # cost paid on entry leg
    acct["cash"] -= budget
    pos = {"id": f"{date_str}-{coin}", "coin": coin, "pair": pair, "opened_ts": ts_ms,
           "date": date_str, "entry_price": float(entry_price), "qty": float(qty),
           "score": float(score), "target_price": float(entry_price * (1 + TP)),
           "deadline_ts": ts_ms + EXIT_UTC_HOUR * 3600_000, "peak": float(entry_price)}
    return pos


def check_exits(acct: dict, positions: list, hcandles: pd.DataFrame,
                prices: dict, now_ms: int) -> list:
    """Returns closed-trade dicts; removes filled positions from `positions`.

    Fill model (matches the backtest simulator):
    - limit sell at +5% fills the first hour whose HIGH >= target price
      (fill exactly at target);
    - else at 12:00 UTC sell at that hour's close;
    - between hourly checks, the live price crossing target also fills;
    - stale positions (no data past deadline) are closed at last known price.
    """
    closed = []
    hcols = ["coin", "ts", "high", "close"]
    H = hcandles[hcols] if len(hcandles) else pd.DataFrame(columns=hcols)
    for p in list(positions):
        entry, target = p["entry_price"], p["target_price"]
        px_now = prices.get(p["pair"])
        if px_now is not None:
            p["peak"] = max(p.get("peak", entry), px_now)
        # 1) hourly-candle fill since entry (first hour whose high touched target)
        filled = None
        if len(H):
            m = H[(H.coin == p["coin"]) & (H.ts >= p["opened_ts"]) & (H.ts <= now_ms)]
            m = m.sort_values("ts")
            hit = m[m.high >= target]
            if len(hit):
                filled = (int(hit.iloc[0].ts), target, "tp")
        # 2) live price crossed target between checks
        if filled is None and px_now is not None and px_now >= target:
            filled = (now_ms, target, "tp_live")
        # 3) time exit at the 12:00 UTC hour's close
        if filled is None and now_ms >= p["deadline_ts"]:
            px = None
            if len(H):
                m = H[(H.coin == p["coin"]) & (H.ts >= p["opened_ts"])].sort_values("ts")
                dl = H[(H.coin == p["coin"]) & (H.ts == p["deadline_ts"])]
                if len(dl):
                    px = float(dl.iloc[0].close)
                elif len(m):
                    px = float(m.iloc[-1].close)
            if px is None:
                px = px_now if px_now is not None else entry
            filled = (now_ms, px, "time")
        if filled is None:
            continue
        ts_fill, exit_price, how = filled
        exit_price = float(exit_price)
        ret_gross = exit_price / entry - 1
        ret_net = (1 + ret_gross) * (1 - COST) - 1
        trade = {"id": p["id"], "coin": p["coin"], "pair": p["pair"], "date": p["date"],
                 "opened_ts": p["opened_ts"], "closed_ts": int(ts_fill),
                 "entry_price": entry, "exit_price": exit_price,
                 "score": p["score"], "qty": p["qty"],
                 "gross_return": ret_gross, "net_return": ret_net,
                 "exit_type": how, "hours_held": round((ts_fill - p["opened_ts"]) / 3600_000, 2),
                 "peak": p.get("peak", entry)}
        closed.append(trade)
        positions.remove(p)
        acct["cash"] += p["qty"] * exit_price * (1 - COST)
    return closed
