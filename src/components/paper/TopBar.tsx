"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { RefreshCw, Zap, CircleCheck, TriangleAlert, Loader2 } from "lucide-react";
import type { EngineMeta, TickResult } from "@/lib/paper";
import { fmtAgo } from "@/lib/paper";

function LiveClock() {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const iv = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(iv);
  }, []);
  const utc = new Intl.DateTimeFormat("en-GB", {
    timeZone: "UTC", hour12: false,
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  }).format(new Date(now));
  const pkt = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Karachi", hour12: false,
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  }).format(new Date(now));
  return (
    <div className="flex items-center gap-3 text-[11px] font-mono text-neutral-500">
      <span suppressHydrationWarning>UTC {utc}</span>
      <span className="text-neutral-300">|</span>
      <span suppressHydrationWarning>PKT {pkt}</span>
    </div>
  );
}

export function TopBar({
  meta, onTick, ticking, lastUpdated, onRefresh,
}: {
  meta: EngineMeta | null;
  onTick: () => Promise<TickResult | null>;
  ticking: boolean;
  lastUpdated: number;
  onRefresh: () => void;
}) {
  const staticMode = process.env.NEXT_PUBLIC_STATIC === "1";
  const fresh = meta ? Date.now() - meta.now < 20 * 60_000 : false;
  return (
    <header className="sticky top-0 z-40 border-b border-neutral-200/80 bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1400px] items-center gap-3 px-4 py-3 sm:gap-4 sm:px-6">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
          <Zap className="h-5 w-5" strokeWidth={2.4} />
        </div>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-[15px] font-semibold tracking-tight text-neutral-900">
            Pump Paper Trader
          </h1>
          <p className="hidden text-[11px] text-neutral-500 sm:block">
            next-day + hourly pump models, paper money only
          </p>
        </div>
        <div className="hidden md:block"><LiveClock /></div>
        <Badge
          variant="outline"
          className={
            fresh
              ? "gap-1.5 border-emerald-200 bg-emerald-50 text-emerald-700"
              : "gap-1.5 border-amber-200 bg-amber-50 text-amber-700"
          }
        >
          {fresh ? <CircleCheck className="h-3 w-3" /> : <TriangleAlert className="h-3 w-3" />}
          {fresh ? "engine live" : "engine idle"}
          {meta && <span className="hidden font-mono text-[10px] text-neutral-400 sm:inline">
            {fmtAgo(meta.now)}
          </span>}
        </Badge>
        <Button
          variant="outline"
          size="icon"
          onClick={onRefresh}
          title="Refresh data"
          className="h-9 w-9 rounded-lg border-neutral-200 hover:bg-neutral-50"
        >
          <RefreshCw className="h-4 w-4" />
        </Button>
        {staticMode ? null : (
          <Button
            size="sm"
            onClick={() => onTick()}
            disabled={ticking}
            className="h-9 rounded-lg bg-emerald-600 px-3 text-[13px] font-medium text-white shadow-sm transition hover:bg-emerald-700 disabled:opacity-60"
          >
            {ticking
              ? <><Loader2 className="h-4 w-4 animate-spin" /> running…</>
              : <><Zap className="h-4 w-4" /> Run tick</>}
          </Button>
        )}
      </div>
      <div className="mx-auto max-w-[1400px] px-4 pb-2 md:hidden"><LiveClock /></div>
    </header>
  );
}
