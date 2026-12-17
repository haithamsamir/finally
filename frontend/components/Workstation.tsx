"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { usePrices } from "@/hooks/usePrices";
import { api } from "@/lib/api";
import { liveTotals } from "@/lib/calc";
import type { Portfolio, Snapshot } from "@/lib/types";
import { ChatPanel } from "./ChatPanel";
import { Header } from "./Header";
import { Heatmap } from "./Heatmap";
import { MainChart } from "./MainChart";
import { Panel } from "./Panel";
import { PnlChart } from "./PnlChart";
import { PositionsTable } from "./PositionsTable";
import { TradeBar } from "./TradeBar";
import { Watchlist } from "./Watchlist";

const EMPTY: Portfolio = { cash_balance: 0, total_value: 0, unrealized_pnl: 0, valuation_complete: true, positions: [] };

/** Top-level layout and data wiring for the trading terminal. */
export function Workstation() {
  const { latest, first, history, status } = usePrices();
  const [portfolio, setPortfolio] = useState<Portfolio>(EMPTY);
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [watchlist, setWatchlist] = useState<string[]>([]);
  const [selected, setSelected] = useState("AAPL");

  const refresh = useCallback(async () => {
    const [p, h, w] = await Promise.all([api.portfolio(), api.history(), api.watchlist()]);
    setPortfolio(p);
    setSnapshots(h);
    setWatchlist(w.map((x) => x.ticker));
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(() => api.history().then(setSnapshots), 30_000);
    return () => clearInterval(id);
  }, [refresh]);

  const prices = useMemo(() => Object.fromEntries(Object.entries(latest).map(([t, u]) => [t, u.price])), [latest]);
  const live = useMemo(() => liveTotals(portfolio, prices), [portfolio, prices]);

  const trade = async (t: string, q: number, side: "buy" | "sell") => {
    await api.trade(t, q, side);
    await refresh();
  };
  const add = async (t: string) => {
    await api.addTicker(t);
    await refresh();
  };
  const remove = async (t: string) => {
    await api.removeTicker(t);
    await refresh();
  };

  return (
    <div className="flex h-screen flex-col">
      <Header total={live.total} cash={portfolio.cash_balance} complete={live.complete} status={status} />
      <div className="flex min-h-0 flex-1">
        <main className="grid min-h-0 flex-1 grid-cols-[minmax(320px,1fr)_2fr] grid-rows-[3fr_2fr] gap-px bg-line">
          <Panel title="Watchlist" testId="watchlist" className="row-span-2">
            <Watchlist tickers={watchlist} prices={prices} first={first} history={history} selected={selected}
              onSelect={setSelected} onAdd={add} onRemove={remove} />
          </Panel>
          <div className="grid min-h-0 grid-cols-[2fr_1fr] gap-px">
            <Panel title={selected} testId="chart-panel">
              <MainChart ticker={selected} points={history[selected] ?? []} />
            </Panel>
            <Panel title="Holdings by weight" testId="heatmap-panel">
              <Heatmap positions={live.positions} />
            </Panel>
          </div>
          <div className="grid min-h-0 grid-cols-[3fr_2fr] gap-px">
            <Panel title="Positions" testId="positions-panel">
              <TradeBar ticker={selected} onTrade={trade} />
              <PositionsTable positions={live.positions} />
            </Panel>
            <Panel title="Portfolio value" testId="pnl-panel">
              <PnlChart history={snapshots} />
            </Panel>
          </div>
        </main>
        <ChatPanel onActions={refresh} />
      </div>
    </div>
  );
}
