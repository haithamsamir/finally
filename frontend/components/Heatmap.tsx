"use client";
import { ResponsiveContainer, Treemap } from "recharts";
import type { Position } from "@/lib/types";

/** Color for a P&L percent: green for profit, red for loss, stronger with size. */
export function pnlColor(p: number | null) {
  if (p == null) return "#30363d";
  const a = Math.min(Math.abs(p) / 5, 1) * 0.7 + 0.25;
  return p >= 0 ? `rgba(63,185,80,${a})` : `rgba(248,81,73,${a})`;
}

interface Cell { x: number; y: number; width: number; height: number; name: string; pnl: number | null }

function Tile({ x, y, width, height, name, pnl }: Cell) {
  return (
    <g data-testid={`heatmap-cell-${name}`} data-pnl={pnl ?? ""}>
      <rect x={x} y={y} width={width} height={height} fill={pnlColor(pnl)} stroke="#0d1117" strokeWidth={2} />
      {width > 40 && height > 28 && (
        <>
          <text x={x + 6} y={y + 16} fill="#e6edf3" fontSize={12} fontWeight={600}>{name}</text>
          <text x={x + 6} y={y + 30} fill="#e6edf3" fontSize={11}>{pnl == null ? "—" : `${pnl >= 0 ? "+" : ""}${pnl.toFixed(1)}%`}</text>
        </>
      )}
    </g>
  );
}

/** Treemap of positions sized by market value, colored by P&L. */
export function Heatmap({ positions }: { positions: Position[] }) {
  const data = positions
    .map((p) => ({ name: p.ticker, size: p.market_value ?? p.quantity * p.avg_cost, pnl: p.pnl_percent }))
    .filter((d) => d.size > 0);
  if (!data.length) return <p className="p-4 text-sm text-muted">Buy a stock to see your holdings here.</p>;
  return (
    <div data-testid="heatmap" className="h-full p-1">
      <ResponsiveContainer width="100%" height="100%">
        <Treemap data={data} dataKey="size" nameKey="name" isAnimationActive={false}
          content={(props) => <Tile {...(props as unknown as Cell)} />} />
      </ResponsiveContainer>
    </div>
  );
}
