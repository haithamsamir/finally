"use client";
import { useEffect, useState } from "react";
import type { PriceUpdate } from "@/lib/types";

export type ConnStatus = "open" | "connecting" | "closed";
export interface PricePoint { t: number; price: number }

const MAX_POINTS = 300;

/** Subscribe to the SSE price stream; keeps latest, first-seen price and history per ticker. */
export function usePrices() {
  const [latest, setLatest] = useState<Record<string, PriceUpdate>>({});
  const [first, setFirst] = useState<Record<string, number>>({});
  const [history, setHistory] = useState<Record<string, PricePoint[]>>({});
  const [status, setStatus] = useState<ConnStatus>("connecting");

  useEffect(() => {
    const es = new EventSource("/api/stream/prices");
    const sync = () =>
      setStatus(es.readyState === EventSource.OPEN ? "open" : es.readyState === EventSource.CONNECTING ? "connecting" : "closed");
    es.onopen = sync;
    es.onerror = sync;
    es.onmessage = (e) => {
      const data: Record<string, PriceUpdate> = JSON.parse(e.data);
      setStatus("open");
      setLatest(data);
      setFirst((f) => {
        const next = { ...f };
        for (const [t, u] of Object.entries(data)) next[t] ??= u.price;
        return next;
      });
      setHistory((h) => {
        const next = { ...h };
        for (const [t, u] of Object.entries(data)) {
          const pts = next[t] ?? [];
          if (pts.at(-1)?.t === u.timestamp) continue;
          next[t] = [...pts, { t: u.timestamp, price: u.price }].slice(-MAX_POINTS);
        }
        return next;
      });
    };
    return () => es.close();
  }, []);

  return { latest, first, history, status };
}
