"use client";

import { useMemo } from "react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import type { EngineState } from "@/lib/paper";

function fmtTs(ts: number) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Karachi", hour12: false,
    month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit",
  }).format(new Date(ts));
}

export function EquityChart({ state }: { state: EngineState | null }) {
  const curve = state?.account.equity_curve ?? [];
  const data = useMemo(
    () => curve.map(p => ({ t: p.ts, eq: p.equity, label: fmtTs(p.ts) })), [curve]);
  const min = data.length ? Math.min(...data.map(d => d.eq)) : 0;
  const max = data.length ? Math.max(...data.map(d => d.eq)) : 1;
  const domain = [Math.floor(min - 5), Math.ceil(max + 5)];

  return (
    <div className="h-[220px] w-full">
      {data.length < 2 ? (
        <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-neutral-200 bg-neutral-50/60 text-xs text-neutral-400">
          equity curve starts appearing as ticks run — one point every 5 minutes
        </div>
      ) : (
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="eqFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#059669" stopOpacity={0.22} />
                <stop offset="100%" stopColor="#059669" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#eeeeec" vertical={false} />
            <XAxis dataKey="label" tick={{ fill: "#a3a3a3", fontSize: 10 }}
              minTickGap={60} axisLine={{ stroke: "#e5e5e2" }} tickLine={false} />
            <YAxis domain={domain as [number, number]}
              tick={{ fill: "#a3a3a3", fontSize: 10 }} width={52}
              axisLine={false} tickLine={false} tickFormatter={(v) => `$${v.toFixed(0)}`} />
            <Tooltip
              contentStyle={{
                borderRadius: 8, borderColor: "#e5e5e2", background: "#ffffff",
                fontSize: 12, color: "#171717", boxShadow: "0 4px 12px rgba(0,0,0,0.06)",
              }}
              labelStyle={{ color: "#737373" }}
              formatter={(v: number) => [`$${Number(v).toFixed(2)}`, "equity"]} />
            <Area type="monotone" dataKey="eq" stroke="#059669" strokeWidth={2}
              fill="url(#eqFill)" isAnimationActive={false} dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
