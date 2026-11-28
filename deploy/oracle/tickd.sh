#!/bin/bash
# tick daemon: one idempotent tick every 5 minutes, monthly retrain after the
# 1st of each month (when the closed month's labels are complete).
set -u
cd /app

MARKER=/app/engine/state/last_retrain_month.txt

while true; do
  echo "[tickd] $(date -u +%FT%TZ) running tick..."
  python3 engine/run_tick.py --json 2>&1 | tail -1 || echo "[tickd] tick failed"

  MONTH_NOW=$(date -u +%Y-%m)
  MONTH_DONE=$(cat "$MARKER" 2>/dev/null || echo none)
  DAY=$(date -u +%d)
  if [ "$MONTH_NOW" != "$MONTH_DONE" ] && [ "$DAY" -ge 02 ]; then
    echo "[tickd] new month -> retraining models..."
    if python3 engine/retrain.py; then
      echo "$MONTH_NOW" > "$MARKER"
      echo "[tickd] retrain done"
    else
      echo "[tickd] retrain FAILED (retries next tick)"
    fi
  fi

  sleep 300
done
