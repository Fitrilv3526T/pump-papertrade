"use client";

import { useCallback, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "@/hooks/use-toast";
import { usePaperData, type TickResult } from "@/lib/paper";
import { TopBar } from "@/components/paper/TopBar";
import { KpiRow } from "@/components/paper/KpiRow";
import { EquityChart } from "@/components/paper/EquityChart";
import { PicksPanel } from "@/components/paper/PicksPanel";
import { PositionsPanel } from "@/components/paper/PositionsPanel";
import { WatchlistPanel } from "@/components/paper/WatchlistPanel";
import { LiveTradesPanel } from "@/components/paper/LiveTradesPanel";
import { BacktestPanel } from "@/components/paper/BacktestPanel";
import { StrategyPanel, ModelHealthPanel, EngineLogPanel } from "@/components/paper/EnginePanels";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Database, ShieldAlert } from "lucide-react";

const fadeUp = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
};

export default function Home() {
  const data = usePaperData(45000);
  const [ticking, setTicking] = useState(false);

  const runTick = useCallback(async (): Promise<TickResult | null> => {
    setTicking(true);
    try {
      const res = await fetch("/api/tick", { method: "POST" });
      const json: TickResult = await res.json();
      if (json.ok) {
        toast({
          title: "Engine tick complete",
          description: (json.actions || ["nothing to do"]).join(" · "),
        });
        data.refresh();
      } else {
        toast({ title: "Tick failed", description: json.error ?? "unknown error", variant: "destructive" });
      }
      return json;
    } catch (e) {
      toast({ title: "Tick failed", description: String(e), variant: "destructive" });
      return null;
    } finally {
      setTicking(false);
    }
  }, [data]);

  const positions = data.state?.positions ?? [];

  return (
    <div className="flex min-h-screen flex-col bg-[#F6F6F4]">
      <TopBar
        meta={data.meta}
        onTick={runTick}
        ticking={ticking}
        lastUpdated={data.updatedAt}
        onRefresh={data.refresh}
      />

      <main className="mx-auto w-full max-w-[1400px] flex-1 space-y-4 px-4 py-4 sm:px-6">
        {/* KPI strip */}
        <motion.div {...fadeUp} transition={{ duration: 0.35 }}>
          <KpiRow state={data.state} trades={data.trades} />
        </motion.div>

        <div className="grid gap-4 lg:grid-cols-3">
          {/* left 2/3 */}
          <div className="space-y-4 lg:col-span-2">
            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.05 }}>
              <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <CardHeader className="flex flex-row items-center justify-between pb-1">
                  <CardTitle className="text-[13px] font-semibold text-neutral-800">
                    Paper account equity
                  </CardTitle>
                  <span className="font-mono text-[11px] text-neutral-400">
                    start ${(data.state?.account.start_cash ?? 2000).toFixed(0)} · 5% per trade
                  </span>
                </CardHeader>
                <CardContent className="pb-3">
                  <EquityChart state={data.state} />
                </CardContent>
              </Card>
            </motion.div>

            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.1 }}>
              <PicksPanel picks={data.picks} />
            </motion.div>

            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.15 }}>
              <PositionsPanel positions={positions} />
            </motion.div>

            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.2 }}>
              <LiveTradesPanel trades={data.trades} />
            </motion.div>

            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.25 }}>
              <BacktestPanel bt={data.backtest} />
            </motion.div>
          </div>

          {/* right 1/3 */}
          <div className="space-y-4">
            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.08 }}>
              <WatchlistPanel watch={data.watch} />
            </motion.div>
            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.12 }}>
              <StrategyPanel meta={data.meta} />
            </motion.div>
            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.16 }}>
              <ModelHealthPanel meta={data.meta} />
            </motion.div>
            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.2 }}>
              <EngineLogPanel log={data.log} />
            </motion.div>
            <motion.div {...fadeUp} transition={{ duration: 0.35, delay: 0.24 }}>
              <Card className="rounded-xl border-neutral-200/90 bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <CardHeader className="pb-2">
                  <CardTitle className="flex items-center gap-2 text-[13px] font-semibold text-neutral-800">
                    <Database className="h-4 w-4 text-neutral-500" /> Data sources
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5 text-[11px] leading-relaxed text-neutral-500">
                  <p><span className="font-medium text-neutral-700">data.binance.vision</span> — official public archive: full coin history, delisted coins included (no survivorship bias).</p>
                  <p><span className="font-medium text-neutral-700">api.binance.com public endpoints</span> — live candles & prices every 5 minutes. No API keys, no orders, ever.</p>
                </CardContent>
              </Card>
            </motion.div>
          </div>
        </div>
      </main>

      <footer className="mt-6 border-t border-neutral-200/70 bg-white/70">
        <div className="mx-auto flex max-w-[1400px] flex-col gap-2 px-4 py-4 text-[11px] leading-relaxed text-neutral-500 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-3.5 w-3.5 text-amber-600" />
            <span>
              Paper trading only — simulated money, no exchange keys, no real orders.
              A probability is not a promise; see the calibration table before trusting any score.
            </span>
          </div>
          <span className="font-mono text-[10px] text-neutral-400">
            pump models rebuilt & validated 2023–2026 walk-forward · not financial advice
          </span>
        </div>
      </footer>
    </div>
  );
}
