# START HERE — Pump Paper Trader website

Live **paper trading** dashboard for the two Binance pump models
(daily + hourly): same picks, same exits, simulated money, no keys.

## What's in this zip

```
pump-papertrader/
├── engine/            Python engine (models + 5-minute tick + paper account)
│   ├── pumpengine/    scoring, features, trading, Binance I/O, state
│   ├── assets/        frozen trained models (GitHub fallback path uses these)
│   ├── state/         the live paper account + installed models
│   ├── bootstrap*.py   cold-start model training (if you ever need it)
│   ├── run_tick.py    one idempotent tick  (the 5-minute job)
│   ├── retrain.py     monthly walk-forward retrain (Oracle path)
│   └── seed_backtest.py  fills the backtest reference panel
├── src/               Next.js dashboard (light theme), reads public/data/*.json
├── public/data/       everything the dashboard shows (state, picks, trades…)
├── deploy/            DEPLOY.md (full guide) + oracle/ Docker+Caddy files
└── .github/workflows/tick.yml   the GitHub Pages + Actions fallback
```

The paper account is live (not reset): `engine/state/state.json` +
`trades.json` carry the equity curve and any open positions — the site
continues where it left off, wherever you deploy it.

## Run it locally (10 minutes)

```bash
pip install -r engine/requirements.txt
python3 engine/run_tick.py        # one tick: ingest, score, monitor
bun install && bun run dev        # dashboard → http://localhost:3000
```
(Python 3.10+, `pandas lightgbm pyarrow numpy requests`; any recent bun.)

## Deploy

Two paths, both fully built — pick per `deploy/DEPLOY.md`:

| | Oracle VPS (primary) | GitHub Pages (fallback) |
|---|---|---|
| Timing | exact 5-minute ticks | best-effort 5–15 min |
| Retraining | automatic, monthly | frozen models in `engine/assets/` |
| Cost | free tier / any $5 VPS | free, zero servers |

- **Oracle VPS**: rsync this folder to `/opt/pumptrader`, then
  `sudo bash deploy/oracle/setup.sh` (Docker + engine + web + Caddy).
  Same setup runs on Hetzner/Racknerd if Oracle signup fails.
- **GitHub Pages**: push to a (private) repo, enable Actions + Pages
  (gh-pages branch) and trigger the `tick` workflow once. Details in
  `deploy/DEPLOY.md` §B.

## Not included in the zip (by design)

- `data/pool_parts/` (~830 MB) — hourly-model training pool. Rebuilds
  with `python3 engine/bootstrap_hourly_full.py` (1–2 h, one time), only
  needed for retraining on a VPS. Monthly retraining writes new parts
  automatically afterwards.
- Candle caches (`engine/state/*.parquet`, ~350 MB) — rebuilt from the
  public Binance REST API on the first tick, automatically.

## Rules the engine plays by (identical to the backtest)

score ≥ 0.20 top-10 at the 00:00 UTC close · 5% of equity per trade ·
+5% limit sell · hard exit 12:00 UTC · 0.2% round-trip cost · paper
money only, no exchange keys, ever.
