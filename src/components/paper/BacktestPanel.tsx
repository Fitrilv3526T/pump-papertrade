"use client";

import { useMemo } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { FlaskConical } from "lucide-react";
import type { Backtest } from "@/lib/paper";
import { fmtPctNum } from "@/lib/paper";

export function BacktestPanel({ bt }: { bt: Backtest | null }) {
  const curve = useMemo(() => (bt?.equity_curve ?? []).map(p => ({
    d: p.date.slice(5), eq: p.equity,
  })), [bt]);
  if (!bt) return null;
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <FlaskConical className="h-4 w-4 text-neutral-500" />
          Backtest reference — the strategy the paper trader follows
        </CardTitle>
        <Badge variant="outline" className="border-neutral-200 font-mono text-[10px] text-neutral-500">
          walk-forward 2023–2026
        </Badge>
      </CardHeader>
      <CardContent className="pb-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { k: "Trades", v: bt.trades_total.toLocaleString() },
            { k: "Mean net / trade", v: `${bt.mean_net_pct}%`, good: bt.mean_net_pct > 0 },
            { k: "Median net", v: `${bt.median_net_pct}%`, good: bt.median_net_pct > 0 },
            { k: "Win rate", v: `${bt.win_pct}%`, good: bt.win_pct > 50 },
            { k: "+5% fills", v: `${bt.tp_fill_pct}%` },
            { k: "Equity $2k →", v: `$${bt.end_equity.toFixed(0)}`, good: bt.end_equity > 2000 },
          ].map(x => (
            <div key={x.k} className="rounded-lg border border-neutral-100 bg-neutral-50/60 p-2.5">
              <div className="text-[10px] font-medium uppercase tracking-wide text-neutral-500">{x.k}</div>
              <div className={`font-mono text-[15px] font-semibold ${
                x.good == null ? "text-neutral-800" : x.good ? "text-emerald-700" : "text-red-600"}`}>
                {x.v}
              </div>
            </div>
          ))}
        </div>
        <div className="mt-4 h-[150px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={curve} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#eeeeec" vertical={false} />
              <XAxis dataKey="d" tick={{ fill: "#a3a3a3", fontSize: 9 }} minTickGap={40}
                axisLine={{ stroke: "#e5e5e2" }} tickLine={false} />
              <YAxis tick={{ fill: "#a3a3a3", fontSize: 9 }} width={44} axisLine={false} tickLine={false}
                tickFormatter={(v) => `$${(v / 1000).toFixed(1)}k`} domain={["auto", "auto"]} />
              <Tooltip contentStyle={{
                borderRadius: 8, borderColor: "#e5e5e2", background: "#ffffff", fontSize: 11,
              }} formatter={(v: number) => [`$${v.toFixed(0)}`, "equity"]} />
              <Line type="monotone" dataKey="eq" stroke="#525252" strokeWidth={1.6} dot={false}
                isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-3 max-h-52 overflow-y-auto rounded-lg border border-neutral-100">
          <Table>
            <TableHeader className="sticky top-0 bg-neutral-50/95 backdrop-blur">
              <TableRow className="hover:bg-transparent">
                <TableHead className="text-[11px]">Year</TableHead>
                <TableHead className="text-[11px]">Trades</TableHead>
                <TableHead className="text-[11px]">Mean net / trade</TableHead>
                <TableHead className="text-right text-[11px]">Win rate</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {Object.entries(bt.by_year).map(([y, s]) => (
                <TableRow key={y}>
                  <TableCell className="py-1.5 font-mono text-[12px] text-neutral-700">{y}</TableCell>
                  <TableCell className="py-1.5 font-mono text-[12px] text-neutral-600">{s.trades}</TableCell>
                  <TableCell className={`py-1.5 font-mono text-[12px] ${
                    s.mean_pct > 0 ? "text-emerald-700" : "text-red-600"}`}>
                    {fmtPctNum(s.mean_pct, 3)}
                  </TableCell>
                  <TableCell className="py-1.5 text-right font-mono text-[12px] text-neutral-600">
                    {s.win_pct}%
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-neutral-500">
          {bt.label}. Same picks as this paper trader (daily top-10, score ≥ 20%),
          same exits (+5% limit, 12:00 UTC time stop). The live paper account above
          now plays the same rules forward in real time.
        </p>
      </CardContent>
    </Card>
  );
}
