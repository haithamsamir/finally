"use client";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Snapshot } from "@/lib/types";
import { usd } from "./format";

/** Total portfolio value over time from recorded snapshots. */
export function PnlChart({ history }: { history: Snapshot[] }) {
  if (!history.length) return <p className="p-4 text-sm text-muted">No portfolio history yet.</p>;
  const data = history.map((s) => ({ t: new Date(s.recorded_at).getTime(), v: s.total_value }));
  const time = (t: number) => new Date(t).toLocaleTimeString();
  return (
    <div data-testid="pnl-chart" className="h-full p-2">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <XAxis dataKey="t" tickFormatter={time} stroke="#7d8590" fontSize={11} minTickGap={60} />
          <YAxis domain={["auto", "auto"]} stroke="#7d8590" fontSize={11} width={70} orientation="right" />
          <Tooltip labelFormatter={(t) => time(Number(t))} formatter={(v) => [usd(Number(v)), "Value"]}
            contentStyle={{ background: "#161b22", border: "1px solid #30363d" }} />
          <Line dataKey="v" stroke="#ecad0a" dot={false} strokeWidth={1.5} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
