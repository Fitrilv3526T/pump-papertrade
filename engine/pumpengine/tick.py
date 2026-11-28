"""Engine tick: idempotent, runs every 5 minutes (cron / Actions / manual).

Order: lock -> price ingest -> hourly candle ingest (once/hour) -> daily
candle ingest (once/day) -> daily score + open paper trades -> hourly score
(watchlist) -> monitor exits + equity point -> save state/meta/log.
Everything is guarded so a missed tick simply catches up on the next one.
"""
from __future__ import annotations
import json, os, time, fcntl
import numpy as np, pandas as pd
from . import binance_io as bio, universe as uni
from . import daily_features as dfx, hourly_features as hfx
from . import models as mdl, trading as trd, state as st

ROOT = st.ROOT
STATE = st.STATE
H_MS = 3600_000
D_MS = 86400_000


def _now_ms() -> int:
    return int(time.time() * 1000)


def _lock(path: str):
    f = open(path, "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        return None


class Engine:
    def __init__(self):
        self.universe = json.load(open(os.path.join(STATE, "universe.json")))
        self.model_d = mdl.load_model(os.path.join(STATE, "model_daily.txt"))
        self.model_h = mdl.load_model(os.path.join(STATE, "model_hourly.txt"))
        self.minfo_d = st.read_json(os.path.join(STATE, "model_daily_info.json"))
        self.minfo_h = st.read_json(os.path.join(STATE, "model_hourly_info.json"))
        self.state = st.read_json(os.path.join(STATE, "state.json")) or self._fresh_state()
        self.trades = st.read_json(os.path.join(STATE, "trades.json")).get("trades", [])
        self.now = _now_ms()
        self.actions = []

    # ---------- state ----------
    def _fresh_state(self):
        acct = trd.new_account()
        return {"account": acct, "positions": [], "last_daily": 0,
                "last_hourly": 0, "last_monitor": 0, "last_retrain_month": ""}

    # ---------- helpers ----------
    def active_pairs(self):
        ym = pd.Timestamp(self.now, unit="ms").strftime("%Y-%m")
        return uni.active_pairs(self.universe, ym)

    def _candles(self, name):
        return st.load_candles(name)

    # ---------- ingest ----------
    def ingest_prices(self) -> dict:
        p = bio.fetch_all_prices()
        self.prices = p
        if p:
            self.actions.append(f"prices: {len(p)} symbols")
        return p

    def ingest_hourly(self):
        hc = self._candles("hcandles.parquet")
        fresh = hc is not None and len(hc) and (self.now - int(hc.ts.max())) < 55 * 60_000
        if fresh:                          # cache fresh enough -> nothing to do
            return
        pairs = self.active_pairs()
        got = bio.fetch_klines_many(pairs, "1h", limit=220)
        rows = []
        for coin, n in got.items():
            if len(n):
                n["coin"] = coin
                rows.append(n)
        if not rows:
            st.log("hourly ingest: no data", "warn")
            return
        new = pd.concat(rows, ignore_index=True)
        old = self._candles("hcandles.parquet")
        if old is not None and len(old):
            both = pd.concat([old, new], ignore_index=True)
        else:
            both = new
        both = both.drop_duplicates(["coin", "ts"], keep="last").sort_values(["coin", "ts"])
        floor = ((self.now // H_MS) - 35 * 24) * H_MS
        both = both[both.ts >= floor]
        st.save_candles("hcandles.parquet", both)
        self.state["last_hourly"] = self.now
        self.actions.append(f"hourly ingest: {len(pairs)} pairs, cache {len(both):,} rows")
        st.log(f"hourly ingest done: {len(pairs)} pairs -> {len(both):,} cached rows")

    def ingest_daily(self):
        dc = self._candles("dcandles.parquet")
        yesterday = pd.Timestamp(self.now, unit="ms").normalize() - pd.Timedelta(days=1)
        fresh = dc is not None and len(dc) and (pd.Timestamp(dc.date.max()) >= yesterday)
        if fresh:                          # already have data through yesterday
            return
        pairs = self.active_pairs()
        # deep fetch on cold cache (ephemeral CI runners), shallow refresh otherwise
        deep = dc is None or not len(dc)
        got = bio.fetch_klines_many(pairs, "1d", limit=400 if deep else 40)
        rows = []
        for coin, n in got.items():
            if len(n):
                n["coin"] = coin
                n["date"] = pd.to_datetime(n.ts, unit="ms").dt.normalize()
                rows.append(n)
        if not rows:
            st.log("daily ingest: no data", "warn")
            return
        new = pd.concat(rows, ignore_index=True)
        old = self._candles("dcandles.parquet")
        if old is not None and len(old):
            both = pd.concat([old, new], ignore_index=True)
        else:
            both = new
        both = both.drop_duplicates(["coin", "date"], keep="last").sort_values(["coin", "date"])
        st.save_candles("dcandles.parquet", both)
        self.state["last_daily_ingest"] = self.now
        self.actions.append(f"daily ingest: {len(both):,} coin-days cached")
        st.log(f"daily ingest done: cache {len(both):,} coin-days")

    # ---------- daily scoring ----------
    def daily_score(self):
        now_ts = pd.Timestamp(self.now, unit="ms")
        today = now_ts.normalize()
        last_day = pd.Timestamp(self.state.get("last_daily_day", "1970-01-01"))
        if last_day >= today:
            return
        dc = self._candles("dcandles.parquet")
        if dc is None or not len(dc):
            st.log("daily score: no candle cache", "warn")
            return
        # features up to yesterday's close
        target_day = today - pd.Timedelta(days=1)
        dc = dc[dc.date <= target_day]
        candles = {}
        for coin, g in dc.groupby("coin"):
            g = g.sort_values("date")
            last_ok = target_day - g.date.iloc[-1]
            if last_ok > pd.Timedelta(days=2):   # alive filter (live proxy)
                continue
            candles[coin] = g
        if "BTC" not in candles:
            st.log("daily score: BTC missing from cache", "warn")
            return
        feats = []
        for coin, g in list(candles.items()):
            g = g.tail(400).copy()             # lookback for features
            g["coin"] = coin
            f = dfx.coin_features(g)
            feats.append(f)
        if not feats:
            return
        F = pd.concat(feats, ignore_index=True)
        F = dfx.add_market_and_ranks(F, candles["BTC"])
        today_rows = F[F.date == target_day].copy()
        if not len(today_rows):
            st.log("daily score: no rows for yesterday", "warn")
            return
        px_map = dc[dc.date == target_day].set_index("coin")["close"]
        today_rows["close_px"] = today_rows.coin.map(px_map).astype(float)
        today_rows["score"] = mdl.score_frame(self.model_d, today_rows, dfx.DCOLS)
        today_rows = today_rows.sort_values("score", ascending=False)
        top = today_rows.head(10)
        picks = top[(top.score >= 0.20) & top.close_px.notna()].copy()
        out = {"day": str(target_day.date()), "generated_ts": self.now,
               "ranked": [], "picks": []}
        picked = set(picks.coin)
        for i, r in enumerate(today_rows.head(20).itertuples()):
            out["ranked"].append({"rank": i + 1, "coin": r.coin,
                                  "score": float(r.score),
                                  "price": float(r.close_px) if np.isfinite(r.close_px) else None,
                                  "logqv": float(r.logqv) if np.isfinite(r.logqv) else None,
                                  "r1": float(r.r1) if np.isfinite(r.r1) else None,
                                  "picked": bool(r.coin in picked)})
        pair_map = self.active_pairs()
        opened = []
        for r in picks.itertuples():
            if len(self.state["positions"]) >= 10:
                break
            pair = pair_map.get(r.coin)
            if pair is None:
                continue
            pos = trd.open_position(self.state["account"], r.coin, pair,
                                    float(r.close_px), r.score, int(today.timestamp() * 1000),
                                    str(today.date()))
            if pos:
                self.state["positions"].append(pos)
                opened.append({"coin": r.coin, "score": float(r.score),
                               "entry": float(r.close_px)})
                out["picks"].append({"coin": r.coin, "pair": pair, "score": float(r.score),
                                     "entry_price": float(r.close_px),
                                     "target_price": float(r.close_px) * 1.05,
                                     "qvol_usd": float(10 ** r.logqv) if np.isfinite(r.logqv) else None})
        self.state["last_daily_day"] = str(today.date())
        self.state["last_daily"] = self.now
        st.save_picks(out)
        # live daily features for the hourly model's d_ join (as of D-1)
        F[F.date >= target_day - pd.Timedelta(days=4)].to_parquet(
            os.path.join(STATE, "daily_feats_live.parquet"))
        self.actions.append(f"daily score: {len(today_rows)} coins, {len(opened)} trades opened")
        st.log(f"daily score done: {len(today_rows)} coins scored, "
               f"{len(opened)} paper trades opened for {today.date()}")

    # ---------- helpers for the hourly score ----------
    def _rebuild_daily_feats_live(self, day) -> "pd.DataFrame":
        """Recompute the last few days of daily features from the candle
        cache (used when daily_feats_live.parquet is missing/stale)."""
        dc = self._candles("dcandles.parquet")
        empty = pd.DataFrame(columns=["date", "coin"])
        if dc is None or not len(dc):
            return empty
        dc = dc[dc.date <= day]
        feats = []
        for coin, g in dc.groupby("coin"):
            g = g.sort_values("date")
            if day - g.date.iloc[-1] > pd.Timedelta(days=2):
                continue
            g = g.tail(400).copy()
            g["coin"] = coin
            f = dfx.coin_features(g)
            feats.append(f)
        if not feats:
            return empty
        F = pd.concat(feats, ignore_index=True)
        F = dfx.add_market_and_ranks(F, dc[dc.coin == "BTC"].sort_values("date").tail(400))
        F[F.date >= day - pd.Timedelta(days=4)].to_parquet(
            os.path.join(STATE, "daily_feats_live.parquet"))
        st.log("rebuilt daily_feats_live from candle cache")
        return F

    # ---------- hourly scoring ----------
    def hourly_score(self):
        last = self.state.get("last_hourly_score", 0)
        if self.now - last < 55 * 60_000:
            return
        hc = self._candles("hcandles.parquet")
        if hc is None or not len(hc):
            return
        # decision row T: features use candles up to and including T-1h.
        # T = open time of the currently forming candle; the REST ingest
        # already cached that in-progress candle as the last row.
        last_hour = (self.now // H_MS) * H_MS
        keep = hc[(hc.ts >= last_hour - 26 * H_MS)]
        feats = []
        for coin, g in keep.groupby("coin"):
            g = g.sort_values("ts")
            if g.ts.iloc[-1] < last_hour - 2 * H_MS:   # stale coin
                continue
            if g.ts.iloc[-1] != last_hour:            # no in-progress candle
                last = g.iloc[-1]
                g = pd.concat([g, pd.DataFrame([{
                    "ts": last_hour, "open": last.close, "high": last.close,
                    "low": last.close, "close": last.close, "volume": 0.0,
                    "quote_volume": 0.0, "count": 0.0,
                    "taker_buy_base": 0.0, "taker_buy_quote": 0.0}])],
                    ignore_index=True)
            g = g.tail(400)
            f = hfx.coin_hourly(g)
            f["coin"] = coin
            f = f[f.ts == last_hour]                  # only the live decision row
            if len(f):
                feats.append(f)
        if not feats:
            return
        F = pd.concat(feats, ignore_index=True)
        F = hfx.add_market(F)
        # join the daily features of D-1 (self-healing if the live file is
        # missing or stale — e.g. on ephemeral CI runners)
        dpath = os.path.join(STATE, "daily_feats_live.parquet")
        day = pd.Timestamp(last_hour, unit="ms").normalize() - pd.Timedelta(days=1)
        D = None
        if os.path.exists(dpath):
            D = pd.read_parquet(dpath)
        if D is None or not (D.date == day).any():
            D = self._rebuild_daily_feats_live(day)
        Dd = D[D.date == day]
        dmap = {r.coin: r for r in Dd.itertuples()}
        arr = np.full((len(F), 69), np.nan, dtype=np.float32)
        for i, coin in enumerate(F.coin.values):
            r = dmap.get(coin)
            if r is not None:
                arr[i] = np.array([getattr(r, c) for c in dfx.DCOLS], dtype=np.float32)
        X = np.concatenate([F[hfx.HFEATS].values.astype(np.float32), arr], axis=1)
        F["score"] = self.model_h.predict(X)
        F = F.sort_values("score", ascending=False)
        out = {"hour": last_hour, "generated_ts": self.now,
               "watchlist": [], "alerts": []}
        pair_map = self.active_pairs()
        for i, r in enumerate(F.head(20).itertuples()):
            out["watchlist"].append({
                "rank": i + 1, "coin": r.coin, "score": float(r.score),
                "pair": pair_map.get(r.coin),
                "r24": float(r.r24) if np.isfinite(r.r24) else None,
                "log_qvol24": float(r.log_qvol24) if np.isfinite(r.log_qvol24) else None,
                "alert": bool(r.score >= 0.30)})
        for r in F[F.score >= 0.30].itertuples():
            out["alerts"].append({"coin": r.coin, "score": float(r.score)})
        self.state["last_hourly_score"] = self.now
        st.save_watchlist(out)
        self.actions.append(f"hourly score: {len(F)} coins at {pd.Timestamp(last_hour, unit='ms')}")
        st.log(f"hourly score done: {len(F)} coins, top={out['watchlist'][0]['coin']} "
               f"@ {out['watchlist'][0]['score']:.2f}")

    # ---------- monitor ----------
    def monitor(self):
        prices = getattr(self, "prices", {}) or bio.fetch_all_prices()
        pair_px = {}
        upm = uni.active_pairs(self.universe, pd.Timestamp(self.now, unit="ms").strftime("%Y-%m"))
        for coin, pair in upm.items():
            px = prices.get(pair)
            if px is not None:
                pair_px[pair] = px
        hc = self._candles("hcandles.parquet")
        positions = self.state["positions"]
        if positions:
            # fresh hourly candles for held coins -> exact +5% fill detection
            held = {p["coin"]: p["pair"] for p in positions}
            fresh = bio.fetch_klines_many(held, "1h", limit=24, workers=8)
            rows = []
            for coin, n in fresh.items():
                if len(n):
                    n = n.copy()
                    n["coin"] = coin
                    rows.append(n)
            if rows:
                Hf = pd.concat([hc, pd.concat(rows, ignore_index=True)]
                               if hc is not None and len(hc)
                               else [pd.concat(rows, ignore_index=True)],
                               ignore_index=True)
            else:
                Hf = hc if hc is not None else pd.DataFrame()
        else:
            Hf = hc if hc is not None else pd.DataFrame()
        closed = trd.check_exits(self.state["account"], positions,
                                 Hf if Hf is not None and len(Hf) else pd.DataFrame(),
                                 pair_px, self.now)
        if closed:
            self.trades += closed
            st.save_trades(self.trades)
            for t in closed:
                st.log(f"trade closed: {t['coin']} {t['exit_type']} "
                       f"net {t['net_return']*100:+.1f}%")
            self.actions.append(f"closed {len(closed)} trades")
        for p in self.state["positions"]:
            px = pair_px.get(p["pair"])
            if px is not None:
                p["last_price"] = float(px)
            lp = p.get("last_price", p["entry_price"])
            p["pnl_pct"] = round((lp / p["entry_price"] - 1) * 100, 2)
        eq = trd.mark_to_market(self.state["account"], self.state["positions"], pair_px)
        curve = self.state["account"].setdefault("equity_curve", [])
        curve.append({"ts": self.now, "equity": round(eq, 2)})
        if len(curve) > 5000:
            self.state["account"]["equity_curve"] = curve[-3000:]
        self.state["account"]["equity_now"] = round(eq, 2)
        self.state["last_monitor"] = self.now

    # ---------- run ----------
    def run(self):
        self.ingest_prices()
        self.ingest_hourly()
        self.ingest_daily()
        self.daily_score()
        self.hourly_score()
        self.monitor()
        st.save_state(self.state)
        meta = self.build_meta()
        st.save_meta(meta)
        return {"ok": True, "actions": self.actions, "meta": meta}

    def build_meta(self):
        dc = self._candles("dcandles.parquet")
        hc = self._candles("hcandles.parquet")
        dc_fresh = (int(dc.date.max().timestamp() * 1000) if dc is not None and len(dc) else 0)
        hc_fresh = (int(hc.ts.max()) if hc is not None and len(hc) else 0)
        pos = self.state["positions"]
        eq = self.state["account"].get("equity_now", self.state["account"]["cash"])
        return {
            "status": "ok", "now": self.now,
            "strategy": {"cost": trd.COST, "take_profit": trd.TP,
                         "entry_utc_hour": trd.ENTRY_UTC_HOUR,
                         "exit_utc_hour": trd.EXIT_UTC_HOUR,
                         "position_fraction": trd.POS_FRAC,
                         "min_score": 0.20, "top_n": 10},
            "models": {
                "daily": {"features": 69, **(self.minfo_d or {})},
                "hourly": {"features": 105, **(self.minfo_h or {})},
            },
            "candles": {"daily_rows": int(len(dc)) if dc is not None else 0,
                        "hourly_rows": int(len(hc)) if hc is not None else 0,
                        "daily_fresh_ms": dc_fresh, "hourly_fresh_ms": hc_fresh},
            "last": {k: self.state.get(k, 0) for k in
                     ("last_daily", "last_hourly", "last_hourly_score", "last_monitor")},
            "account": {"equity": round(eq, 2), "cash": round(self.state["account"]["cash"], 2),
                        "open_positions": len(pos)},
        }


OUT_STATE = st.STATE  # engine/state (internal state JSON mirror)


def run_tick():
    lock = _lock(os.path.join(STATE, "tick.lock"))
    if lock is None:
        return {"ok": False, "error": "another tick is already running"}
    try:
        e = Engine()
        return e.run()
    except Exception as ex:
        st.log(f"tick failed: {ex}", "error")
        return {"ok": False, "error": str(ex)}
    finally:
        try:
            lock.close()
        except Exception:
            pass
