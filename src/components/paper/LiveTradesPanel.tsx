"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { History } from "lucide-react";
import type { Trade } from "@/lib/paper";
import { fmtPctNum, fmtPrice } from "@/lib/paper";

const exitBadge = (t: Trade) => {
  if (t.exit_type.startsWith("tp")) {
    return <Badge className="bg-emerald-600 text-[10px] text-white hover:bg-emerald-600">+5% filled</Badge>;
  }
  return <Badge variant="outline" className="border-neutral-200 text-[10px] text-neutral-600">12:00 exit</Badge>;
};

export function LiveTradesPanel({ trades }: { trades: Trade[] }) {
  const [filter, setFilter] = useState<"all" | "win" | "loss">("all");
  const sorted = [...trades].sort((a, b) => b.closed_ts - a.closed_ts);
  const shown = filter === "all" ? sorted
    : filter === "win" ? sorted.filter(t => t.net_return > 0)
    : sorted.filter(t => t.net_return <= 0);
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <History className="h-4 w-4 text-emerald-600" />
          Live paper trades
        </CardTitle>
        <div className="flex gap-1">
          {(["all", "win", "loss"] as const).map(f => (
            <button key={f}
              onClick={() => setFilter(f)}
              className={`rounded-md px-2 py-0.5 text-[11px] font-medium transition ${
                filter === f
                  ? "bg-neutral-900 text-white"
                  : "text-neutral-500 hover:bg-neutral-100"}`}>
              {f === "win" ? "wins" : f === "loss" ? "losses" : `all (${trades.length})`}
            </button>
          ))}
        </div>
      </CardHeader>
      <CardContent className="pb-4">
        <div className="max-h-80 overflow-y-auto rounded-lg border border-neutral-100">
          <Table>
            <TableHeader className="sticky top-0 bg-neutral-50/95 backdrop-blur">
              <TableRow className="hover:bg-transparent">
                <TableHead className="text-[11px]">Date</TableHead>
                <TableHead className="text-[11px]">Coin</TableHead>
                <TableHead className="hidden text-[11px] sm:table-cell">Score</TableHead>
                <TableHead className="hidden text-[11px] md:table-cell">Entry → Exit</TableHead>
                <TableHead className="text-[11px]">Net</TableHead>
                <TableHead className="text-right text-[11px]">Exit</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {shown.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-6 text-center text-xs text-neutral-400">
                    no closed paper trades yet
                  </TableCell>
                </TableRow>
              )}
              {shown.map(t => (
                <TableRow key={t.id + t.closed_ts}>
                  <TableCell className="py-1.5 font-mono text-[11px] text-neutral-500">{t.date}</TableCell>
                  <TableCell className="py-1.5 text-[13px] font-medium text-neutral-900">{t.coin}</TableCell>
                  <TableCell className="hidden py-1.5 font-mono text-[12px] text-neutral-600 sm:table-cell">
                    {(t.score * 100).toFixed(0)}%
                  </TableCell>
                  <TableCell className="hidden py-1.5 font-mono text-[11px] text-neutral-500 md:table-cell">
                    {fmtPrice(t.entry_price)} → {fmtPrice(t.exit_price)}
                  </TableCell>
                  <TableCell className={`py-1.5 font-mono text-[13px] font-semibold tabular-nums ${
                    t.net_return > 0 ? "text-emerald-700" : "text-red-600"}`}>
                    {fmtPctNum(t.net_return * 100)}
                  </TableCell>
                  <TableCell className="py-1.5 text-right">{exitBadge(t)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </CardContent>
    </Card>
  );
}
