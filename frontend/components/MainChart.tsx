"use client";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { PricePoint } from "@/hooks/usePrices";

const time = (t: number) => new Date(t * 1000).toLocaleTimeString();

/** Larger price chart for the selected ticker. */
export function MainChart({ ticker, points }: { ticker: string; points: PricePoint[] }) {
  if (points.length < 2) return <p className="p-4 text-sm text-muted">Waiting for {ticker} prices…</p>;
  return (
    <div data-testid="main-chart" className="h-full p-2">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points}>
          <defs>
            <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#209dd7" stopOpacity={0.35} />
              <stop offset="1" stopColor="#209dd7" stopOpacity={0} />
            </linearGradient>
          </defs>
          <XAxis dataKey="t" tickFormatter={time} stroke="#7d8590" fontSize={11} minTickGap={60} />
          <YAxis domain={["auto", "auto"]} stroke="#7d8590" fontSize={11} width={60} orientation="right" />
          <Tooltip labelFormatter={(t) => time(Number(t))} formatter={(v) => [Number(v).toFixed(2), ticker]}
            contentStyle={{ background: "#161b22", border: "1px solid #30363d" }} />
          <Area dataKey="price" stroke="#209dd7" strokeWidth={1.5} fill="url(#fill)" isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
