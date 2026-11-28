"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { CandlestickChart, ArrowUpRight, Timer } from "lucide-react";
import type { Position } from "@/lib/paper";
import { fmtPrice, fmtPctNum } from "@/lib/paper";

function PositionCard({ p }: { p: Position }) {
  const now = Date.now();
  const span = 12 * 3600_000;
  const elapsed = Math.min(1, Math.max(0, (now - p.opened_ts) / span));
  const minsLeft = Math.max(0, Math.round((p.deadline_ts - now) / 60000));
  const pnl = p.pnl_pct ?? 0;
  const distance = (p.target_price / (p.last_price ?? p.entry_price) - 1) * 100;
  return (
    <div className="rounded-xl border border-neutral-200/90 bg-white p-3.5 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-[15px] font-semibold text-neutral-900">{p.coin}</span>
          <span className="font-mono text-[10px] text-neutral-400">{p.pair}</span>
        </div>
        <span className={`font-mono text-[15px] font-semibold tabular-nums ${
          pnl > 0 ? "text-emerald-700" : pnl < 0 ? "text-red-600" : "text-neutral-600"}`}>
          {fmtPctNum(pnl)}
        </span>
      </div>
      <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
        <div>
          <div className="text-neutral-400">entry</div>
          <div className="font-mono text-[12px] text-neutral-700">{fmtPrice(p.entry_price)}</div>
        </div>
        <div>
          <div className="text-neutral-400">now</div>
          <div className="font-mono text-[12px] text-neutral-700">{fmtPrice(p.last_price ?? p.entry_price)}</div>
        </div>
        <div>
          <div className="text-neutral-400">target +5%</div>
          <div className="font-mono text-[12px] text-emerald-700">{fmtPrice(p.target_price)}</div>
        </div>
      </div>
      <div className="mt-2.5 flex items-center gap-2">
        <Timer className="h-3.5 w-3.5 text-neutral-400" />
        <Progress value={elapsed * 100} className="h-1.5 flex-1" />
        <span className="font-mono text-[10px] text-neutral-500">
          {minsLeft > 0 ? `${Math.floor(minsLeft / 60)}h ${minsLeft % 60}m to 12:00 UTC exit` : "exiting"}
        </span>
      </div>
      <div className="mt-2 flex items-center justify-between text-[10px] text-neutral-400">
        <span>score {(p.score * 100).toFixed(1)}% · size {fmtPrice(p.qty * p.entry_price)} $</span>
        <span className="flex items-center gap-1">
          <ArrowUpRight className="h-3 w-3" />
          {isFinite(distance) ? `${distance.toFixed(1)}% to fill` : "—"}
        </span>
      </div>
    </div>
  );
}

export function PositionsPanel({ positions }: { positions: Position[] }) {
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <CandlestickChart className="h-4 w-4 text-emerald-600" />
          Open paper positions
        </CardTitle>
        <Badge variant="outline" className="border-neutral-200 font-mono text-[11px] text-neutral-600">
          {positions.length} open
        </Badge>
      </CardHeader>
      <CardContent>
        {positions.length === 0 ? (
          <div className="flex h-24 items-center justify-center rounded-lg border border-dashed border-neutral-200 text-xs text-neutral-400">
            no open positions — next entries open at 00:00 UTC
          </div>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
            {positions.map(p => <PositionCard key={p.id} p={p} />)}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
