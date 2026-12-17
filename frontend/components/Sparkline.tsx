"use client";
import { Line, LineChart, YAxis } from "recharts";
import type { PricePoint } from "@/hooks/usePrices";

/** Tiny line chart of prices since page load. */
export function Sparkline({ points, up }: { points: PricePoint[]; up: boolean }) {
  return (
    <LineChart width={80} height={24} data={points}>
      <YAxis hide domain={["dataMin", "dataMax"]} />
      <Line dataKey="price" dot={false} strokeWidth={1.25} stroke={up ? "#3fb950" : "#f85149"} isAnimationActive={false} />
    </LineChart>
  );
}
