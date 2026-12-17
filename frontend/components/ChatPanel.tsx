"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import type { ChatAction, ChatMessage } from "@/lib/types";
import { usd } from "./format";

/** Collapsible AI assistant sidebar with inline action results. */
export function ChatPanel({ onActions }: { onActions: () => void }) {
  const [open, setOpen] = useState(true);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => { api.chatHistory().then(setMessages).catch(() => {}); }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [messages, loading]);

  async function send(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text) return;
    setInput("");
    setMessages((m) => [...m, msg("user", text, null)]);
    setLoading(true);
    try {
      const res = await api.chat(text);
      setMessages((m) => [...m, msg("assistant", res.message, res.actions)]);
    } catch (err) {
      setMessages((m) => [...m, msg("assistant", (err as Error).message, null)]);
    } finally {
      setLoading(false);
      onActions();
    }
  }

  if (!open)
    return (
      <button data-testid="chat-toggle" onClick={() => setOpen(true)} className="border-l border-line bg-panel px-2 text-xs text-muted [writing-mode:vertical-rl] hover:text-fg">
        Open assistant
      </button>
    );

  return (
    <aside data-testid="chat-panel" className="flex w-80 shrink-0 flex-col border-l border-line bg-panel">
      <div className="flex items-center border-b border-line px-3 py-1.5">
        <h2 className="text-xs font-semibold text-muted">Assistant</h2>
        <button data-testid="chat-toggle" onClick={() => setOpen(false)} aria-label="Collapse assistant" className="ml-auto text-muted hover:text-fg">›</button>
      </div>
      <div data-testid="chat-messages" className="flex-1 space-y-3 overflow-auto p-3 text-sm">
        {!messages.length && <p className="text-muted">Ask about your portfolio, or say “buy 5 NVDA”.</p>}
        {messages.map((m) => <Bubble key={m.id} m={m} />)}
        {loading && <p data-testid="chat-loading" className="animate-pulse text-muted">Thinking…</p>}
        <div ref={end} />
      </div>
      <form onSubmit={send} className="flex gap-1 border-t border-line p-2">
        <input data-testid="chat-input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Message FinAlly" className="field flex-1" />
        <button data-testid="chat-send" disabled={loading} className="btn bg-purple">Send</button>
      </form>
    </aside>
  );
}

function msg(role: ChatMessage["role"], content: string, actions: ChatAction[] | null): ChatMessage {
  return { id: crypto.randomUUID(), role, content, actions, created_at: new Date().toISOString() };
}

function Bubble({ m }: { m: ChatMessage }) {
  const user = m.role === "user";
  return (
    <div data-testid={`chat-message-${m.role}`} className={user ? "ml-8 rounded bg-blue/15 px-2 py-1.5" : "mr-4"}>
      <p className="whitespace-pre-wrap">{m.content}</p>
      {m.actions?.map((a, i) => <Action key={i} a={a} />)}
    </div>
  );
}

function Action({ a }: { a: ChatAction }) {
  const ok = a.status === "executed";
  const what = a.type === "trade"
    ? `${a.side === "buy" ? "Bought" : "Sold"} ${a.quantity} ${a.ticker}${ok && a.price ? ` at ${usd(a.price)}` : ""}`
    : `${a.action === "add" ? "Added" : "Removed"} ${a.ticker} ${a.action === "add" ? "to" : "from"} watchlist`;
  return (
    <p data-testid="chat-action" data-status={a.status} className={`mt-1 border-l-2 pl-2 text-xs ${ok ? "border-up text-up" : "border-down text-down"}`}>
      {ok ? what : `Failed: ${a.type} ${a.ticker} — ${a.error}`}
    </p>
  );
}
