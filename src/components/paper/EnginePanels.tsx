"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Cog, BookOpen, ScrollText } from "lucide-react";
import type { EngineMeta, LogEntry } from "@/lib/paper";
import { fmtAgo } from "@/lib/paper";

export function StrategyPanel({ meta }: { meta: EngineMeta | null }) {
  const s = meta?.strategy;
  const rules = s ? [
    `Entry: 00:00 UTC daily close, top-10 ranked coins with score ≥ ${(s.min_score * 100).toFixed(0)}%`,
    `Position size: ${(s.position_fraction * 100).toFixed(0)}% of equity per trade`,
    `Limit sell at +${(s.take_profit * 100).toFixed(0)}% — sell into the spike`,
    `If unfilled by ${String(s.exit_utc_hour).padStart(2, "0")}:00 UTC, exit at that hour's close`,
    `Costs: ${(s.cost * 100).toFixed(1)}% round-trip, like the backtest`,
  ] : ["waiting for engine meta…"];
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <BookOpen className="h-4 w-4 text-emerald-600" /> Strategy rules (live)
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ol className="ml-4 list-decimal space-y-1.5 text-[12px] leading-relaxed text-neutral-600 marker:text-neutral-300">
          {rules.map((r, i) => <li key={i}>{r}</li>)}
        </ol>
      </CardContent>
    </Card>
  );
}

export function ModelHealthPanel({ meta }: { meta: EngineMeta | null }) {
  const m = meta;
  if (!m) return null;
  const rows = [
    ["Daily model", m.models.daily.best_iteration
      ? `${m.models.daily.best_iteration} trees · pool ${m.models.daily.train_rows?.toLocaleString()} rows`
      : "—"],
    ["Hourly model", m.models.hourly.best_iteration
      ? `${m.models.hourly.best_iteration} trees · pool ${m.models.hourly.train_rows?.toLocaleString()} rows`
      : "—"],
    ["Daily candle cache", `${m.candles.daily_rows.toLocaleString()} coin-days · ${fmtAgo(m.candles.daily_fresh_ms)}`],
    ["Hourly candle cache", `${m.candles.hourly_rows.toLocaleString()} candles · ${fmtAgo(m.candles.hourly_fresh_ms)}`],
    ["Last hourly score", fmtAgo(m.last.last_hourly_score)],
    ["Last daily score", fmtAgo(m.last.last_daily)],
  ];
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <Cog className="h-4 w-4 text-emerald-600" /> Engine & model health
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-auto">
          <table className="w-full text-[12px]">
            <tbody>
              {rows.map(([k, v]) => (
                <tr key={k} className="border-b border-neutral-50 last:border-0">
                  <td className="py-1.5 pr-2 text-neutral-500">{k}</td>
                  <td className="py-1.5 text-right font-mono text-[11px] text-neutral-700">{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}

export function EngineLogPanel({ log }: { log: LogEntry[] }) {
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <ScrollText className="h-4 w-4 text-emerald-600" /> Engine log
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-44 rounded-lg border border-neutral-100 bg-neutral-50/50 p-2">
          {log.length === 0 && <div className="p-2 text-[11px] text-neutral-400">no log entries yet</div>}
          <div className="space-y-1 font-mono text-[10.5px] leading-relaxed">
            {log.slice().reverse().map((e, i) => (
              <div key={i} className="flex gap-2">
                <span className="shrink-0 text-neutral-400">
                  {new Date(e.t * 1000).toISOString().slice(11, 19)}
                </span>
                <span className={
                  e.level === "error" ? "text-red-600"
                  : e.level === "warn" ? "text-amber-600" : "text-neutral-600"}>
                  {e.msg}
                </span>
              </div>
            ))}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}
