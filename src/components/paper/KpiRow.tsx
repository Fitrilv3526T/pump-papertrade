"use client";

import { Card, CardContent } from "@/components/ui/card";
import { Wallet, Activity, Target, Trophy, Scale, Layers } from "lucide-react";
import type { EngineState, Trade } from "@/lib/paper";
import { fmtUsd, fmtPctNum, liveStats } from "@/lib/paper";

export function KpiRow({ state, trades }: { state: EngineState | null; trades: Trade[] }) {
  const equity = state?.account.equity_now ?? state?.account.cash ?? 0;
  const start = state?.account.start_cash ?? 2000;
  const totalRet = equity / start - 1;
  const st = liveStats(trades);
  const openN = state?.positions?.length ?? 0;
  const todayPnl = (() => {
    if (!state?.account.equity_curve?.length) return null;
    const curve = state.account.equity_curve;
    const today = new Date().toISOString().slice(0, 10);
    const todayPts = curve.filter(p => new Date(p.ts).toISOString().slice(0, 10) === today);
    const base = todayPts.length ? start : start;
    return todayPts.length ? (todayPts[todayPts.length - 1].equity / base - 1) : null;
  })();

  const items = [
    { label: "Account equity", icon: Wallet, main: fmtUsd(equity),
      sub: `${fmtPctNum(totalRet * 100, 2)} all-time`, good: totalRet >= 0 },
    { label: "Open positions", icon: Layers, main: String(openN),
      sub: openN ? "marked to market" : "no open paper trades", good: null },
    { label: "Closed trades", icon: Activity, main: String(st.n),
      sub: "live paper session", good: null },
    { label: "Win rate", icon: Trophy, main: st.winRate != null ? `${(st.winRate * 100).toFixed(1)}%` : "—",
      sub: "of closed live trades", good: st.winRate != null && st.winRate > 0.5 },
    { label: "Avg net / trade", icon: Scale,
      main: st.avgNet != null ? fmtPctNum(st.avgNet * 100, 2) : "—",
      sub: "after 0.2% cost", good: st.avgNet != null ? st.avgNet > 0 : null },
    { label: "Day P&L", icon: Target, main: todayPnl != null ? fmtPctNum(todayPnl * 100, 2) : "—",
      sub: "since 00:00 UTC", good: todayPnl != null ? todayPnl >= 0 : null },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {items.map((it) => (
        <Card key={it.label} className="gap-2 rounded-xl border-neutral-200/90 bg-white p-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium uppercase tracking-wide text-neutral-500">
              {it.label}
            </span>
            <it.icon className="h-3.5 w-3.5 text-neutral-400" />
          </div>
          <div className={`text-xl font-semibold tabular-nums tracking-tight ${
            it.good == null ? "text-neutral-900"
            : it.good ? "text-emerald-700" : "text-red-600"}`}>
            {it.main}
          </div>
          <div className="text-[11px] text-neutral-500">{it.sub}</div>
        </Card>
      ))}
    </div>
  );
}
