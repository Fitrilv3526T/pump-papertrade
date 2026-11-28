# Pump Paper Trader

Live **paper trading** dashboard for the two Binance pump prediction models
(next-day + hourly): same picks, same exits, simulated money, zero keys.

## What it is

- **Engine** (`engine/`, Python): LightGBM models rebuilt from
  `data.binance.vision` exactly per the reproduction guides (69 daily
  features, 105 hourly features, walk-forward protocol). Every 5 minutes it
  ingests public Binance data, scores all coins, opens paper trades at the
  00:00 UTC close (top-10 ranked, score ≥ 20%, 5% of equity each), places
  a +5% limit sell, force-exits at 12:00 UTC, and logs everything.
- **Dashboard** (`src/`, Next.js + Tailwind, light theme): equity curve,
  today's picks with scores, live positions, hourly watchlist, trade
  history, backtest reference, engine log and health.
- **Deploy**: `deploy/DEPLOY.md` — Oracle VPS (primary, Docker, 5-minute
  cron, monthly retraining) or GitHub Pages + Actions (fallback).

## Quick start (local)

```bash
pip install -r engine/requirements.txt
python3 engine/bootstrap.py       # trains both models (~10-15 min)
python3 engine/seed_backtest.py   # backtest reference panel
python3 engine/run_tick.py        # one live tick
bun install && bun run dev        # dashboard at localhost:3000
```

## Data & safety

- Sources: `data.binance.vision` (history, includes delisted coins — no
  survivorship bias) and `api.binance.com` public endpoints (live). No API
  keys, no orders, ever.
- Paper money only. A probability is not a promise — see the calibration
  table in the guides before trusting any score.
