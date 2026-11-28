"""Engine state: JSON files for the frontend + local parquet caches.

Atomic writes only (tmp file + rename) so the web app never reads a
half-written file.
"""
from __future__ import annotations
import json, os, tempfile, time
import pandas as pd

ROOT = os.environ.get("PT_ROOT", "/home/z/my-project")
STATE = os.path.join(ROOT, "engine", "state")
OUT = os.path.join(ROOT, "public", "data")


def _atomic_json(path: str, obj):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, allow_nan=False, default=float)
    os.replace(tmp, path)


def _dual_json(name: str, obj):
    """Internal truth in engine/state + frontend view in public/data."""
    _atomic_json(os.path.join(STATE, name), obj)
    _atomic_json(os.path.join(OUT, name), obj)


def read_json(path: str, default=None):
    try:
        return json.load(open(path))
    except Exception:
        return default if default is not None else {}


def save_state(state: dict):
    state.setdefault("_meta", {})["saved_at"] = time.time()
    _dual_json("state.json", state)


def save_trades(trades: list):
    _dual_json("trades.json", {"trades": trades})


def save_picks(picks: dict):
    _atomic_json(os.path.join(OUT, "picks_daily.json"), picks)


def save_watchlist(watch: dict):
    _atomic_json(os.path.join(OUT, "watchlist_hourly.json"), watch)


def save_meta(meta: dict):
    _atomic_json(os.path.join(OUT, "meta.json"), meta)


def save_backtest(bt: dict):
    _atomic_json(os.path.join(OUT, "backtest.json"), bt)


def log(msg: str, level: str = "info"):
    entry = {"t": time.time(), "level": level, "msg": str(msg)[:300]}
    path = os.path.join(OUT, "engine_log.jsonl")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "a") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass
    print(f"[{level}] {msg}", flush=True)


def read_log_tail(n: int = 40):
    path = os.path.join(OUT, "engine_log.jsonl")
    if not os.path.exists(path):
        return []
    try:
        lines = open(path).read().strip().split("\n")[-n:]
        return [json.loads(x) for x in lines if x.strip()]
    except Exception:
        return []


def load_candles(name: str) -> pd.DataFrame | None:
    p = os.path.join(STATE, name)
    return pd.read_parquet(p) if os.path.exists(p) else None


def save_candles(name: str, df: pd.DataFrame):
    df.to_parquet(os.path.join(STATE, name))
