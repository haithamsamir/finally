import type { Position } from "@/lib/types";
import { pct, signColor, usd } from "./format";

/** Table of open positions with live P&L. */
export function PositionsTable({ positions }: { positions: Position[] }) {
  if (!positions.length) return <p className="p-4 text-sm text-muted">No open positions.</p>;
  return (
    <table data-testid="positions-table" className="w-full text-sm">
      <thead className="text-xs text-muted">
        <tr className="border-b border-line">
          {["Ticker", "Qty", "Avg cost", "Price", "P&L", "%"].map((h, i) => (
            <th key={h} className={`px-3 py-1 font-normal ${i ? "text-right" : "text-left"}`}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {positions.map((p) => (
          <tr key={p.ticker} data-testid={`position-row-${p.ticker}`} className="border-b border-line/60">
            <td className="px-3 py-1 font-semibold">{p.ticker}</td>
            <td data-testid={`position-qty-${p.ticker}`} className="num px-3 text-right">{p.quantity}</td>
            <td className="num px-3 text-right">{usd(p.avg_cost)}</td>
            <td className="num px-3 text-right">{usd(p.current_price)}</td>
            <td className={`num px-3 text-right ${signColor(p.unrealized_pnl)}`}>{usd(p.unrealized_pnl)}</td>
            <td className={`num px-3 text-right ${signColor(p.pnl_percent)}`}>{pct(p.pnl_percent)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
