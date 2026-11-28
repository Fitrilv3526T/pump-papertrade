"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { CalendarClock, Sparkles, Check } from "lucide-react";
import type { DailyPicks } from "@/lib/paper";
import { fmtPrice, fmtUsd, fmtPct, fmtUtc, scoreColor } from "@/lib/paper";

export function PicksPanel({ picks }: { picks: DailyPicks | null }) {
  const ranked = picks?.ranked ?? [];
  const picksList = picks?.picks ?? [];
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <CalendarClock className="h-4 w-4 text-emerald-600" />
          Today&apos;s daily model picks
        </CardTitle>
        <div className="flex items-center gap-2 text-[11px] text-neutral-500">
          {picks ? (
            <>
              <span className="font-mono">features from {picks.day} close</span>
              <Badge variant="outline" className="border-emerald-200 bg-emerald-50 font-medium text-emerald-700">
                {picksList.length} pick{picksList.length === 1 ? "" : "s"}
              </Badge>
            </>
          ) : <span>waiting for first daily score</span>}
        </div>
      </CardHeader>
      <CardContent className="pb-4">
        {picksList.length > 0 && (
          <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {picksList.map(p => (
              <div key={p.coin} className="rounded-lg border border-emerald-100 bg-gradient-to-br from-emerald-50/80 to-white p-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-neutral-900">{p.coin}</span>
                  <span className={`font-mono text-sm font-semibold ${scoreColor(p.score)}`}>
                    {(p.score * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-neutral-500">
                  <span>entry ${fmtPrice(p.entry_price)}</span>
                  <span>limit sell ${fmtPrice(p.target_price)} (+5%)</span>
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px]">
                  <span className="text-neutral-500">day vol {fmtUsd(p.qvol_usd)}</span>
                  <span className="font-mono text-neutral-400">exit 12:00 UTC</span>
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="max-h-72 overflow-y-auto rounded-lg border border-neutral-100">
          <Table>
            <TableHeader className="sticky top-0 bg-neutral-50/95 backdrop-blur">
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-10 text-[11px]">#</TableHead>
                <TableHead className="text-[11px]">Coin</TableHead>
                <TableHead className="text-[11px]">Score</TableHead>
                <TableHead className="hidden text-[11px] sm:table-cell">Close</TableHead>
                <TableHead className="hidden text-[11px] md:table-cell">1d return</TableHead>
                <TableHead className="hidden text-[11px] md:table-cell">Day volume</TableHead>
                <TableHead className="text-right text-[11px]">Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {ranked.map(r => (
                <TableRow key={r.coin} className={r.picked ? "bg-emerald-50/40" : ""}>
                  <TableCell className="py-1.5 font-mono text-[11px] text-neutral-400">{r.rank}</TableCell>
                  <TableCell className="py-1.5 text-[13px] font-medium text-neutral-900">{r.coin}</TableCell>
                  <TableCell className="w-28 py-1.5">
                    <div className="flex items-center gap-2">
                      <span className={`w-12 font-mono text-[12px] font-medium ${scoreColor(r.score)}`}>
                        {(r.score * 100).toFixed(1)}%
                      </span>
                      <Progress value={Math.min(100, r.score * 160)} className="h-1.5 w-14" />
                    </div>
                  </TableCell>
                  <TableCell className="hidden py-1.5 font-mono text-[12px] text-neutral-600 sm:table-cell">
                    {fmtPrice(r.price)}
                  </TableCell>
                  <TableCell className={`hidden py-1.5 font-mono text-[12px] md:table-cell ${
                    r.r1 == null ? "text-neutral-400" : r.r1 > 0 ? "text-emerald-700" : "text-red-600"}`}>
                    {fmtPct(r.r1)}
                  </TableCell>
                  <TableCell className="hidden py-1.5 font-mono text-[12px] text-neutral-600 md:table-cell">
                    {r.logqv == null ? "—" : fmtUsd(Math.pow(10, r.logqv))}
                  </TableCell>
                  <TableCell className="py-1.5 text-right">
                    {r.picked
                      ? <Badge className="gap-1 bg-emerald-600 text-[10px] text-white hover:bg-emerald-600">
                          <Check className="h-3 w-3" /> traded
                        </Badge>
                      : r.score >= 0.20
                        ? <Badge variant="outline" className="border-amber-200 bg-amber-50 text-[10px] text-amber-700">watch</Badge>
                        : <span className="text-[10px] text-neutral-400">—</span>}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-neutral-500">
          Paper trades open at 00:00 UTC for coins in the top-10 with score ≥ 20%.
          Historical calibration: 20–30% scores pumped about 1 in 4 times; 30–50% about 1 in 3.
        </p>
      </CardContent>
    </Card>
  );
}

export function PicksFallback() {
  return (
    <Card className="rounded-xl border-neutral-200/90 bg-white">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
          <Sparkles className="h-4 w-4 text-neutral-300" /> Today&apos;s daily model picks
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex h-32 items-center justify-center rounded-lg border border-dashed border-neutral-200 text-xs text-neutral-400">
          first daily score runs on the next tick
        </div>
      </CardContent>
    </Card>
  );
}
