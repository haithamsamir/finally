import type { ChatMessage, ChatAction, Portfolio, Snapshot } from "./types";

/** Fetch JSON from the backend; throws Error(detail) on non-2xx. */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json" },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail ?? `Request failed (${res.status})`);
  return body as T;
}

const post = (body: unknown) => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  portfolio: () => request<Portfolio>("/api/portfolio"),
  history: () => request<Snapshot[]>("/api/portfolio/history"),
  trade: (ticker: string, quantity: number, side: "buy" | "sell") =>
    request("/api/portfolio/trade", post({ ticker, quantity, side })),
  watchlist: () => request<{ ticker: string; price: number | null }[]>("/api/watchlist"),
  addTicker: (ticker: string) => request("/api/watchlist", post({ ticker })),
  removeTicker: (ticker: string) => request(`/api/watchlist/${ticker}`, { method: "DELETE" }),
  chatHistory: () => request<ChatMessage[]>("/api/chat"),
  chat: (message: string) => request<{ message: string; actions: ChatAction[] }>("/api/chat", post({ message })),
};
