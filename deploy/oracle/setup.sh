#!/bin/bash
# One-command setup on a fresh Oracle VPS (or any Debian/Ubuntu server).
# Run as root. Expects this repo (with data/pool_parts and
# download/final_strategy_trades_2023_2026.csv) at /opt/pumptrader.
set -euo pipefail

REPO=/opt/pumptrader

echo "== 1/5 docker =="
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi

echo "== 2/5 fonts & firewall =="
# oracle images ship a strict iptables setup; docker needs these rules
if command -v iptables >/dev/null; then
  iptables -C INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null || iptables -I INPUT -p tcp --dport 80 -j ACCEPT
  iptables -C INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null || iptables -I INPUT -p tcp --dport 443 -j ACCEPT
fi
# oracle: also open 80/443 in the Security List / NSG of your instance (console)

echo "== 3/5 engine state present? =="
if [ ! -f "$REPO/engine/state/model_daily.txt" ]; then
  cat <<'EOF'
No trained models found in engine/state.

Run the bootstrap first (from a machine with the repo, or here):
  cd $REPO
  python3 engine/bootstrap_daily.py     # downloads history, trains daily model
  python3 engine/bootstrap_hourly.py    # trains hourly model from data/pool_parts
  python3 engine/seed_backtest.py       # backtest reference panel
Then re-run this script.
EOF
  exit 1
fi

echo "== 4/5 build containers =="
cd "$REPO/deploy/oracle"
docker compose build

echo "== 5/5 start =="
docker compose up -d
sleep 5
docker compose ps

IP=$(curl -s ifconfig.me || echo "<your-ip>")
cat <<EOF

DONE.
 - Site:     http://$IP  (or https://your-domain once DNS points here)
 - Engine:   docker logs -f pumptrader-engine-1
 - Manual:   docker compose run --rm engine python3 engine/run_tick.py
 - Retrain:  automatic on the 2nd of each month (docker logs show it)

Edit deploy/oracle/Caddyfile: replace pump.example.com with your domain
(or switch to the :80 block), then:
  docker compose restart caddy
EOF
