"""Seed the reference backtest panel from the final strategy trades CSV
(3,486 walk-forward trades, 2023-2026, net of 0.2% cost). Clearly labeled
as BACKTEST — separate from the live paper account.

Output: public/data/backtest.json (stats + equity curve + recent trades)
"""
from __future__ import annotations
import os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pumpengine import state as st


def main():
    ROOT = st.ROOT
    csv = os.path.join(ROOT, "download", "final_strategy_trades_2023_2026.csv")
    if not os.path.exists(csv):
        print("no backtest csv found, skipping")
        return
    t = pd.read_csv(csv)
    t["date"] = pd.to_datetime(t["date"])
    t = t.sort_values("date")
    rets = t.net_return.values
    win = float((rets > 0).mean() * 100)
    # portfolio curve: each trade risks 5% of equity
    by_day = t.groupby("date").net_return.apply(lambda x: np.sum(0.05 * x))
    eq = 2000.0 * np.cumprod(1 + by_day.values)
    curve = [{"date": str(d.date()), "equity": round(float(e), 2)}
             for d, e in zip(by_day.index, eq)]
    years = {}
    for y, g in t.groupby(t.date.dt.year):
        years[str(y)] = {"trades": int(len(g)), "mean_pct": round(float(g.net_return.mean() * 100), 3),
                         "win_pct": round(float((g.net_return > 0).mean() * 100), 1)}
    out = {
        "label": "Final strategy, walk-forward 2023-01-01 to 2026-11-26, net of 0.2% cost",
        "trades_total": int(len(t)),
        "mean_net_pct": round(float(rets.mean() * 100), 3),
        "median_net_pct": round(float(np.median(rets) * 100), 3),
        "win_pct": round(win, 1),
        "tp_fill_pct": round(float((t.frac_exited_at_tp > 0).mean() * 100), 1),
        "start": str(t.date.min().date()), "end": str(t.date.max().date()),
        "start_equity": 2000.0,
        "end_equity": round(float(eq[-1]), 2),
        "by_year": years,
        "equity_curve": curve[-180:],
        "recent_trades": [
            {"date": str(r.date.date()), "coin": r.coin, "score": round(float(r.score), 3),
             "net_pct": round(float(r.net_return * 100), 2),
             "tp_filled": bool(r.frac_exited_at_tp > 0),
             "hours_held": round(float(r.hours_held), 1)}
            for r in t.tail(60).itertuples()],
    }
    st.save_backtest(out)
    print(f"backtest.json written: {len(t)} trades, mean {out['mean_net_pct']}%, "
          f"win {out['win_pct']}%")


if __name__ == "__main__":
    main()
