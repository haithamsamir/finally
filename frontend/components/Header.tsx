import type { ConnStatus } from "@/hooks/usePrices";
import { usd } from "./format";

const DOT: Record<ConnStatus, string> = { open: "bg-up", connecting: "bg-accent", closed: "bg-down" };

/** Top bar: brand, live total value, cash, connection status. */
export function Header({ total, cash, complete, status }: { total: number; cash: number; complete: boolean; status: ConnStatus }) {
  return (
    <header className="flex items-center gap-8 border-b border-line bg-panel px-4 py-2">
      <h1 className="text-lg font-bold tracking-tight">
        Fin<span className="text-accent">Ally</span>
      </h1>
      <div className="ml-auto flex items-baseline gap-2">
        <span className="text-xs text-muted">Portfolio</span>
        <span data-testid="total-value" className="num text-lg font-semibold">{usd(total)}</span>
        {!complete && <span data-testid="valuation-incomplete" className="text-xs text-accent" title="Some holdings have no price yet">partial</span>}
      </div>
      <div className="flex items-baseline gap-2">
        <span className="text-xs text-muted">Cash</span>
        <span data-testid="cash-balance" className="num text-lg">{usd(cash)}</span>
      </div>
      <span data-testid="connection-status" data-status={status} title={`Price stream: ${status}`} className={`h-2.5 w-2.5 rounded-full ${DOT[status]}`} />
    </header>
  );
}
