import type { ReactNode } from "react";

/** Titled panel frame used across the workstation. */
export function Panel({ title, children, className = "", testId }: { title: string; children: ReactNode; className?: string; testId?: string }) {
  return (
    <section data-testid={testId} className={`flex min-h-0 flex-col border border-line bg-panel ${className}`}>
      <h2 className="border-b border-line px-3 py-1.5 text-xs font-semibold text-muted">{title}</h2>
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
    </section>
  );
}
