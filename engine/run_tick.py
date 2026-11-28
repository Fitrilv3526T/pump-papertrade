"""Engine tick entrypoint: python3 engine/run_tick.py [--json]

Runs one idempotent tick (price ingest, hourly/daily ingest if due, daily
picks + paper trades if due, hourly watchlist if due, exit monitor) and
prints the result. Safe to call every 5 minutes.
"""
from __future__ import annotations
import json, sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pumpengine.tick import run_tick

if __name__ == "__main__":
    res = run_tick()
    if "--json" in sys.argv:
        print(json.dumps(res, default=float))
    else:
        print("OK" if res.get("ok") else f"FAILED: {res.get('error')}")
        for a in res.get("actions", []):
            print(" -", a)
