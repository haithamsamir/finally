import type { Portfolio, Position } from "./types";

export type Prices = Record<string, number>;

/** Reprice a position with a live price, falling back to the API's price. */
export function livePosition(p: Position, prices: Prices): Position {
  const price = prices[p.ticker] ?? p.current_price;
  if (price == null) return { ...p, current_price: null, market_value: null, unrealized_pnl: null, pnl_percent: null };
  const cost = p.quantity * p.avg_cost;
  const value = p.quantity * price;
  return {
    ...p,
    current_price: price,
    market_value: value,
    unrealized_pnl: value - cost,
    pnl_percent: cost ? ((value - cost) / cost) * 100 : 0,
  };
}

/** Live total = cash + sum of priced positions; complete only if every holding is priced. */
export function liveTotals(portfolio: Portfolio, prices: Prices) {
  const positions = portfolio.positions.map((p) => livePosition(p, prices));
  const priced = positions.filter((p) => p.market_value != null);
  const total = portfolio.cash_balance + priced.reduce((s, p) => s + p.market_value!, 0);
  const pnl = priced.reduce((s, p) => s + p.unrealized_pnl!, 0);
  return { positions, total, pnl, complete: priced.length === positions.length };
}

/** Flash direction for a price change, or null when unchanged. */
export function flashFor(prev: number | undefined, next: number): "up" | "down" | null {
  if (prev == null || prev === next) return null;
  return next > prev ? "up" : "down";
}

/** Percent change from the first price seen since page load. */
export function changeSinceLoad(first: number | undefined, current: number | undefined): number | null {
  if (first == null || current == null || first === 0) return null;
  return ((current - first) / first) * 100;
}
