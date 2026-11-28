"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/* ---------- types ---------- */

export interface Position {
  id: string;
  coin: string;
  pair: string;
  date: string;
  opened_ts: number;
  entry_price: number;
  qty: number;
  score: number;
  target_price: number;
  deadline_ts: number;
  peak: number;
  last_price?: number;
  pnl_pct?: number;
}

export interface Trade {
  id: string;
  coin: string;
  pair: string;
  date: string;
  opened_ts: number;
  closed_ts: number;
  entry_price: number;
  exit_price: number;
  score: number;
  qty: number;
  gross_return: number;
  net_return: number;
  exit_type: string;
  hours_held: number;
}

export interface EquityPoint { ts: number; equity: number }

export interface AccountState {
  cash: number;
  start_cash: number;
  opened: number;
  equity_curve: EquityPoint[];
  equity_now?: number;
}

export interface EngineState {
  account: AccountState;
  positions: Position[];
  last_daily?: number;
  last_hourly?: number;
  last_monitor?: number;
  _meta?: { saved_at: number };
}

export interface RankedRow {
  rank: number;
  coin: string;
  score: number;
  price: number | null;
  logqv: number | null;
  r1: number | null;
  picked: boolean;
}

export interface PickRow {
  coin: string;
  pair: string;
  score: number;
  entry_price: number;
  target_price: number;
  qvol_usd: number | null;
}

export interface DailyPicks {
  day: string;
  generated_ts: number;
  ranked: RankedRow[];
  picks: PickRow[];
}

export interface WatchRow {
  rank: number;
  coin: string;
  score: number;
  pair: string | null;
  r24: number | null;
  log_qvol24: number | null;
  alert: boolean;
}

export interface Watchlist {
  hour: number;
  generated_ts: number;
  watchlist: WatchRow[];
  alerts: { coin: string; score: number }[];
}

export interface ModelInfo {
  best_iteration?: number;
  train_rows?: number;
  es_rows?: number;
  es_pos?: number;
  train_seconds?: number;
}

export interface EngineMeta {
  status: string;
  now: number;
  strategy: {
    cost: number; take_profit: number; entry_utc_hour: number;
    exit_utc_hour: number; position_fraction: number; min_score: number; top_n: number;
  };
  models: { daily: ModelInfo & { features: number }; hourly: ModelInfo & { features: number } };
  candles: { daily_rows: number; hourly_rows: number; daily_fresh_ms: number; hourly_fresh_ms: number };
  last: Record<string, number>;
  account: { equity: number; cash: number; open_positions: number };
}

export interface BacktestTrade {
  date: string; coin: string; score: number; net_pct: number;
  tp_filled: boolean; hours_held: number;
}

export interface Backtest {
  label: string;
  trades_total: number;
  mean_net_pct: number;
  median_net_pct: number;
  win_pct: number;
  tp_fill_pct: number;
  start: string; end: string;
  start_equity: number; end_equity: number;
  by_year: Record<string, { trades: number; mean_pct: number; win_pct: number }>;
  equity_curve: { date: string; equity: number }[];
  recent_trades: BacktestTrade[];
}

export interface LogEntry { t: number; level: string; msg: string }

export interface TickResult {
  ok: boolean;
  actions?: string[];
  error?: string;
}

/* ---------- fetching ---------- */

async function fetchJson<T>(url: string, fallback: T): Promise<T> {
  try {
    const res = await fetch(`${url}?t=${Date.now()}`, { cache: "no-store" });
    if (!res.ok) return fallback;
    return (await res.json()) as T;
  } catch {
    return fallback;
  }
}

export interface PaperData {
  state: EngineState | null;
  meta: EngineMeta | null;
  picks: DailyPicks | null;
  watch: Watchlist | null;
  trades: Trade[];
  backtest: Backtest | null;
  log: LogEntry[];
  updatedAt: number;
  loading: boolean;
  refresh: () => void;
}

export function usePaperData(pollMs = 45000): PaperData {
  const [data, setData] = useState({
    state: null, meta: null, picks: null, watch: null,
    trades: [] as Trade[], backtest: null, log: [] as LogEntry[],
    updatedAt: 0, loading: true,
  });

  const load = useCallback(async () => {
    const [state, meta, picks, watch, trades, backtest, logText] = await Promise.all([
      fetchJson<EngineState | null>("data/state.json", null),
      fetchJson<EngineMeta | null>("data/meta.json", null),
      fetchJson<DailyPicks | null>("data/picks_daily.json", null),
      fetchJson<Watchlist | null>("data/watchlist_hourly.json", null),
      fetchJson<{ trades?: Trade[] }>("data/trades.json", {}),
      fetchJson<Backtest | null>("data/backtest.json", null),
      fetch("data/engine_log.jsonl?t=" + Date.now()).then(r => (r.ok ? r.text() : "")).catch(() => ""),
    ]);
    let log: LogEntry[] = [];
    try {
      log = logText.trim().split("\n").slice(-60).filter(Boolean).map(l => {
        try { return JSON.parse(l); } catch { return null; }
      }).filter(Boolean);
    } catch { /* ignore */ }
    setData({
      state, meta, picks, watch,
      trades: trades.trades || [], backtest, log,
      updatedAt: Date.now(), loading: false,
    });
  }, []);

  useEffect(() => {
    const t = setTimeout(load, 0);
    const iv = setInterval(load, pollMs);
    return () => { clearTimeout(t); clearInterval(iv); };
  }, [load, pollMs]);

  return { ...data, refresh: load };
}

/* ---------- formatting ---------- */

export const fmtUsd = (v: number | null | undefined, digits = 2): string => {
  if (v == null || !isFinite(v)) return "—";
  if (Math.abs(v) >= 1e9) return `$${(v / 1e9).toFixed(1)}B`;
  if (Math.abs(v) >= 1e6) return `$${(v / 1e6).toFixed(1)}M`;
  if (Math.abs(v) >= 1e3) return `$${(v / 1e3).toFixed(1)}K`;
  return `$${v.toFixed(digits)}`;
};

export const fmtPct = (v: number | null | undefined, digits = 1, signed = true): string => {
  if (v == null || !isFinite(v)) return "—";
  const s = signed && v > 0 ? "+" : "";
  return `${s}${(v * 100).toFixed(digits)}%`;
};

export const fmtPctNum = (v: number | null | undefined, digits = 1, signed = true): string => {
  if (v == null || !isFinite(v)) return "—";
  const s = signed && v > 0 ? "+" : "";
  return `${s}${v.toFixed(digits)}%`;
};

export const fmtPrice = (v: number | null | undefined): string => {
  if (v == null || !isFinite(v)) return "—";
  if (v >= 100) return v.toFixed(2);
  if (v >= 1) return v.toFixed(4);
  if (v >= 0.01) return v.toFixed(5);
  return v.toExponential(3);
};

export const fmtUtc = (ts: number | null | undefined): string => {
  if (!ts) return "—";
  return new Date(ts).toISOString().replace("T", " ").slice(0, 19) + " UTC";
};

export const fmtPkt = (ts: number | null | undefined): string => {
  if (!ts) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Karachi", hour12: false,
    year: "numeric", month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit",
  }).format(new Date(ts)) + " PKT";
};

export const fmtAgo = (ts: number | null | undefined): string => {
  if (!ts) return "—";
  const s = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  return `${Math.floor(s / 3600)}h ago`;
};

export const scoreColor = (s: number): string => {
  if (s >= 0.3) return "text-emerald-700";
  if (s >= 0.2) return "text-emerald-600";
  if (s >= 0.1) return "text-amber-600";
  return "text-neutral-500";
};

/* ---------- live stats ---------- */

export function liveStats(trades: Trade[]) {
  if (!trades.length) return { n: 0, winRate: null, avgNet: null, medianNet: null };
  const rets = trades.map(t => t.net_return);
  const sorted = [...rets].sort((a, b) => a - b);
  return {
    n: trades.length,
    winRate: rets.filter(r => r > 0).length / rets.length,
    avgNet: rets.reduce((a, b) => a + b, 0) / rets.length,
    medianNet: sorted[Math.floor(sorted.length / 2)],
  };
}
