import { describe, expect, it } from "vitest";
import { changeSinceLoad, flashFor, liveTotals } from "./calc";
import type { Portfolio } from "./types";

const pos = (ticker: string, quantity: number, avg_cost: number, current_price: number | null) => ({
  ticker, quantity, avg_cost, current_price, market_value: null, unrealized_pnl: null, pnl_percent: null,
});

describe("liveTotals", () => {
  const portfolio: Portfolio = {
    cash_balance: 1000, total_value: 0, unrealized_pnl: 0, valuation_complete: true,
    positions: [pos("AAPL", 10, 100, 100), pos("MSFT", 2, 50, null)],
  };

  it("uses live prices over API prices", () => {
    const t = liveTotals(portfolio, { AAPL: 110, MSFT: 60 });
    expect(t.total).toBe(1000 + 1100 + 120);
    expect(t.pnl).toBe(100 + 20);
    expect(t.complete).toBe(true);
    expect(t.positions[0].pnl_percent).toBeCloseTo(10);
  });

  it("excludes unpriced holdings and marks incomplete", () => {
    const t = liveTotals(portfolio, {});
    expect(t.total).toBe(2000);
    expect(t.complete).toBe(false);
    expect(t.positions[1].current_price).toBeNull();
  });
});

describe("flashFor", () => {
  it("returns direction or null", () => {
    expect(flashFor(undefined, 5)).toBeNull();
    expect(flashFor(5, 5)).toBeNull();
    expect(flashFor(5, 6)).toBe("up");
    expect(flashFor(6, 5)).toBe("down");
  });
});

describe("changeSinceLoad", () => {
  it("computes percent from first price", () => {
    expect(changeSinceLoad(100, 105)).toBeCloseTo(5);
    expect(changeSinceLoad(undefined, 105)).toBeNull();
  });
});
