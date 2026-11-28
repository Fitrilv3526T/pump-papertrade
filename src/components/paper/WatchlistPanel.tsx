"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Radio, BellRing } from "lucide-react";
import type { Watchlist } from "@/lib/paper";
import { fmtPct, fmtUsd, scoreColor } from "@/lib/paper";

export function WatchlistPanel({ watch }: { watch: Watchlist | null }) {
  const rows = watch?.watchlist ?? [];
  const hourStr = watch ? new Date(watch.hour).toISOString().replace("T", " ").slice(0, 16) + " UTC" : "—";
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <Radio className="h-4 w-4 text-emerald-600" />
          Hourly model watchlist
        </CardTitle>
        <span className="font-mono text-[10px] text-neutral-500">{hourStr}</span>
      </CardHeader>
      <CardContent className="pb-4">
        <div className="max-h-72 overflow-y-auto rounded-lg border border-neutral-100">
          <Table>
            <TableHeader className="sticky top-0 bg-neutral-50/95 backdrop-blur">
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-8 text-[11px]">#</TableHead>
                <TableHead className="text-[11px]">Coin</TableHead>
                <TableHead className="text-[11px]">Score</TableHead>
                <TableHead className="hidden text-[11px] sm:table-cell">24h ret</TableHead>
                <TableHead className="hidden text-[11px] sm:table-cell">24h vol</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="py-6 text-center text-xs text-neutral-400">
                    first hourly score runs on the next tick
                  </TableCell>
                </TableRow>
              )}
              {rows.map(w => (
                <TableRow key={w.coin}>
                  <TableCell className="py-1.5 font-mono text-[11px] text-neutral-400">{w.rank}</TableCell>
                  <TableCell className="py-1.5">
                    <span className="text-[13px] font-medium text-neutral-900">{w.coin}</span>
                    {w.alert && (
                      <Badge className="ml-2 gap-1 border-amber-200 bg-amber-50 px-1.5 text-[9px] font-medium text-amber-700 hover:bg-amber-50">
                        <BellRing className="h-2.5 w-2.5" /> alert
                      </Badge>
                    )}
                  </TableCell>
                  <TableCell className={`py-1.5 font-mono text-[12px] font-medium ${scoreColor(w.score)}`}>
                    {(w.score * 100).toFixed(1)}%
                  </TableCell>
                  <TableCell className={`hidden py-1.5 font-mono text-[12px] sm:table-cell ${
                    w.r24 == null ? "text-neutral-400" : w.r24 > 0 ? "text-emerald-700" : "text-red-600"}`}>
                    {fmtPct(w.r24)}
                  </TableCell>
                  <TableCell className="hidden py-1.5 font-mono text-[12px] text-neutral-600 sm:table-cell">
                    {w.log_qvol24 == null ? "—" : fmtUsd(Math.pow(10, w.log_qvol24))}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-neutral-500">
          Probability that the coin touches +20% within 24h from the last hourly close.
          Watchlist only — the backtest showed hourly alerts as <em>entries</em> lose money;
          they flag pumps early instead. Score ≥ 30% historically hit about 1 in 3.
        </p>
      </CardContent>
    </Card>
  );
}
