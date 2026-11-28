# Paper Trading Website — Deploy Guide

Live paper trading for the two pump prediction models (daily + hourly):
the same picks, the same exits (+5% limit sell, 12:00 UTC time stop), the
same 0.2% cost — played forward with simulated money.

Two deployment paths are included:

| | PRIMARY: Oracle VPS | FALLBACK: GitHub Pages |
|---|---|---|
| Cadence | exactly every 5 minutes | "every 5 min" best-effort (often 5–15 min, sometimes skipped) |
| Monthly retraining | automatic (2nd of each month) | no — models are frozen copies in `engine/assets/` |
| Run button ("Run tick") | works | hidden (no server) |
| Cost | free tier (needs card, never charged) | free, zero servers |
| Swap | any ~$5/mo VPS works identically (Hetzner, Racknerd…) | — |

Recommendation: run the Oracle VPS as primary. Keep the GitHub Pages
fallback in the same repo as a free mirror you can switch to any time
(e.g. if the VPS is down for a day, the paper account history follows
the state — both paths write the same JSON).

---

## What the engine does (both paths)

Every 5 minutes (one "tick", idempotent, safe to re-run anytime):

1. **Prices** — one public REST call for all symbols (no key).
2. **Hourly ingest** (when stale) — 1h klines for ~800 pairs.
3. **Daily ingest** (when stale) — 1d klines.
4. **Daily score** (once per UTC day) — the 69 daily features as of
   yesterday's close, LightGBM score, top-10 ranked ∩ score ≥ 20%,
   open paper trades at the 00:00 UTC close, 5% of equity each.
5. **Hourly score** (once per hour) — the 105-feature hourly model,
   top-20 watchlist + score ≥ 30% alerts (watchlist only, not entries —
   that is how it was validated).
6. **Monitor** — limit fills at +5% (hourly candle highs + live price),
   12:00 UTC time exits, equity curve point, JSON state writes.

Everything is stored as JSON under `public/data/` — the same files the
dashboard reads, on both deployment paths.

---

## A. Oracle VPS (primary)

### A1. Get the instance
1. Oracle Cloud → Create account (card needed for verification, the
   Always-Free tier is never charged).
2. Compute → Create Instance → Image: Ubuntu 22.04/24.04, Shape:
   **VM.Standard.A1.Flex, 4 OCPU + 24 GB RAM** (Always Free), 100 GB boot
   volume.
3. Save the SSH key. In the instance's Security List / NSG, open ports
   **80 and 443** (ingress, 0.0.0.0/0).

### A2. Put the project on the server
```bash
ssh ubuntu@<instance-ip>
sudo mkdir -p /opt/pumptrader && sudo chown $USER /opt/pumptrader
# from your machine (the repo includes engine/, src/, deploy/,
# download/final_strategy_trades_2023_2026.csv and data/pool_parts):
rsync -av --exclude node_modules --exclude .next ./ ubuntu@<ip>:/opt/pumptrader/
```
`data/pool_parts` (~830 MB) is the hourly model's training pool — include it.

### A3. Bootstrap the models (once)
```bash
cd /opt/pumptrader
sudo apt update && sudo apt install -y python3-pip python3-venv
python3 -m venv .venv && . .venv/bin/activate
pip install -r engine/requirements.txt
python3 engine/bootstrap.py          # ~10-15 min: downloads + trains both models
```
(If you skipped rsyncing `data/pool_parts`, instead run
`python3 engine/bootstrap_daily.py` then
`python3 engine/bootstrap_hourly_full.py` — the latter rebuilds the pool
from the 1h archive, 1–2 hours one time.)

### A4. Start the site
```bash
sudo bash deploy/oracle/setup.sh
```
That installs Docker, builds both containers, and starts:
- **engine** — the 5-minute tick daemon + monthly retrain,
- **web** — the Next.js dashboard (light theme),
- **caddy** — automatic HTTPS once you point a domain at the instance.

With no domain yet the site is on `http://<instance-ip>` (switch the
Caddyfile to the `:80` block). With a domain: edit
`deploy/oracle/Caddyfile`, set your hostname, `docker compose restart caddy`.

### A5. Day-to-day
```bash
cd /opt/pumptrader/deploy/oracle
docker compose logs -f engine          # engine log
docker compose run --rm engine python3 engine/run_tick.py   # manual tick
docker compose run --rm engine python3 engine/retrain.py    # manual retrain
```
The engine re-opens the backtest state: it is the same paper account
wherever it runs.

### A6. If you never get an Oracle account
The identical setup runs on any ~$5/month VPS (Hetzner CX22, Racknerd…):
repeat A2–A5 on that box. Nothing changes.

---

## B. GitHub Pages (fallback)

1. Push this repo to a **private** GitHub repository (your picks shouldn't
   be public; private repos still run Actions, 2,000 free minutes/month —
   the tick uses ~8–10).
2. Repo Settings → Pages → Source: **gh-pages branch / root** (the
   workflow creates the branch on its first run).
3. Enable Actions (the `.github/workflows/tick.yml` schedules `*/5`).
4. First run: trigger it manually — Actions tab → **tick** → Run workflow.
   It restores nothing (empty state), runs one tick, builds the static
   site, publishes `gh-pages`. Site: `https://<user>.github.io/<repo>/`.

What to expect (honestly):
- Timing is GitHub-cron quality: most ticks run on schedule to +5–15 min
  late; busy minutes can skip a slot. Positions are still opened at the
  correct 00:00 UTC prices (entry price is yesterday's close, whenever the
  run happens) and exits use candle data, so results stay honest.
- The dashboard is the same, minus the "Run tick" button (no server) and
  minus monthly retraining (models are the frozen copies in
  `engine/assets/` — refresh them by retraining on your machine/VPS and
  committing the new files).
- State durability: `public/data/*.json` (account, trades, picks,
  watchlist) are committed to `gh-pages` every run — that *is* the paper
  account. The candle caches are rebuilt from REST each run.

---

## C. Switching between paths / disaster recovery

- Same repo, same engine, same state format. Moving to the VPS: rsync the
  repo including `public/data/` and `engine/state/` — the account history
  continues where it left off.
- To reset the paper account: delete `engine/state/state.json`,
  `engine/state/trades.json` and `public/data/*.json`.

## D. Sanity numbers to check after the first tick

From the dashboard or `public/data/meta.json`:
- ~500–800 coins scored per day, 3–8 picks with score ≥ 20%,
- engine log shows `hourly ingest`, `daily score`, `hourly score`,
- equity starts at $2,000; every +5% fill nets +4.8% after cost;
- the backtest panel shows the walk-forward reference: +0.42% mean per
  trade, 69.8% winners, 3,486 trades (2023–2026).
