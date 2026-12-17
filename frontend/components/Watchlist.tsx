"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { PricePoint } from "@/hooks/usePrices";
import { changeSinceLoad, flashFor } from "@/lib/calc";
import { Sparkline } from "./Sparkline";
import { pct, signColor } from "./format";

interface Props {
  tickers: string[];
  prices: Record<string, number>;
  first: Record<string, number>;
  history: Record<string, PricePoint[]>;
  selected: string;
  onSelect: (t: string) => void;
  onAdd: (t: string) => Promise<void>;
  onRemove: (t: string) => void;
}

/** Watchlist with flashing prices, change since load and sparklines. */
export function Watchlist({ tickers, prices, first, history, selected, onSelect, onAdd, onRemove }: Props) {
  const [input, setInput] = useState("");
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await onAdd(input.trim().toUpperCase());
      setInput("");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div>
      <form onSubmit={submit} className="flex gap-1 border-b border-line p-2">
        <input data-testid="watchlist-add-input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Add ticker" className="field flex-1 uppercase" />
        <button data-testid="watchlist-add-button" className="btn bg-blue">Add</button>
      </form>
      {error && <p data-testid="watchlist-error" className="px-2 py-1 text-xs text-down">{error}</p>}
      <table className="w-full text-sm">
        <tbody>
          {tickers.map((t) => (
            <Row key={t} ticker={t} price={prices[t]} change={changeSinceLoad(first[t], prices[t])} points={history[t] ?? []}
              active={t === selected} onSelect={() => onSelect(t)} onRemove={() => onRemove(t)} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Row({ ticker, price, change, points, active, onSelect, onRemove }: {
  ticker: string; price?: number; change: number | null; points: PricePoint[]; active: boolean; onSelect: () => void; onRemove: () => void;
}) {
  const flash = useFlash(price);
  return (
    <tr data-testid={`watchlist-row-${ticker}`} onClick={onSelect}
      className={`group cursor-pointer border-b border-line/60 ${active ? "bg-blue/10" : "hover:bg-white/[0.03]"}`}>
      <td className={`py-1.5 pl-3 font-semibold ${active ? "text-blue" : ""}`}>{ticker}</td>
      <td data-testid={`watchlist-price-${ticker}`} className={`num px-1 text-right transition-colors duration-500 ${flash}`}>
        {price?.toFixed(2) ?? "—"}
      </td>
      <td className={`num px-1 text-right text-xs ${signColor(change)}`}>{pct(change)}</td>
      <td className="px-1"><Sparkline points={points} up={(change ?? 0) >= 0} /></td>
      <td className="pr-2 text-right">
        <button data-testid={`watchlist-remove-${ticker}`} aria-label={`Remove ${ticker}`}
          onClick={(e) => { e.stopPropagation(); onRemove(); }}
          className="text-muted opacity-0 hover:text-down focus:opacity-100 group-hover:opacity-100">×</button>
      </td>
    </tr>
  );
}

/** Returns a flash class briefly after the price changes. */
function useFlash(price?: number) {
  const prev = useRef(price);
  const [flash, setFlash] = useState("");
  useEffect(() => {
    const dir = flashFor(prev.current, price!);
    prev.current = price;
    if (!dir || price == null) return;
    setFlash(dir === "up" ? "bg-up/30" : "bg-down/30");
    const id = setTimeout(() => setFlash(""), 300);
    return () => clearTimeout(id);
  }, [price]);
  return flash;
}
