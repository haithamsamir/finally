"use client";
import { useState } from "react";

/** Market order entry: ticker, quantity, buy/sell. Errors shown inline. */
export function TradeBar({ ticker, onTrade }: { ticker: string; onTrade: (t: string, q: number, side: "buy" | "sell") => Promise<void> }) {
  const [symbol, setSymbol] = useState("");
  const [qty, setQty] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function trade(side: "buy" | "sell") {
    setError("");
    setBusy(true);
    try {
      await onTrade((symbol || ticker).trim().toUpperCase(), Number(qty), side);
      setQty("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 p-2">
      <input data-testid="trade-ticker" value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder={ticker} className="field w-24 uppercase" aria-label="Ticker" />
      <input data-testid="trade-quantity" value={qty} onChange={(e) => setQty(e.target.value)} placeholder="Quantity" type="number" min="0" step="any" className="field w-28" aria-label="Quantity" />
      <button data-testid="trade-buy" disabled={busy} onClick={() => trade("buy")} className="btn bg-up/80">Buy</button>
      <button data-testid="trade-sell" disabled={busy} onClick={() => trade("sell")} className="btn bg-down/80">Sell</button>
      {error && <span data-testid="trade-error" className="text-xs text-down">{error}</span>}
    </div>
  );
}
