import { APIRequestContext, Page, expect } from "@playwright/test";

/** Parse "$10,000.00" style text into a number. */
export const money = (s: string) => Number(s.replace(/[^0-9.-]/g, ""));

/** Read a numeric value from an element by test id. */
export async function readNumber(page: Page, testId: string) {
  return money((await page.getByTestId(testId).textContent()) ?? "");
}

/** Sell every open position via the API so tests start from a clean portfolio. */
export async function sellAll(request: APIRequestContext) {
  const p = await (await request.get("/api/portfolio")).json();
  for (const pos of p.positions) {
    const r = await request.post("/api/portfolio/trade", {
      data: { ticker: pos.ticker, quantity: pos.quantity, side: "sell" },
    });
    expect(r.ok()).toBeTruthy();
  }
}

/** Wait until the SSE stream has delivered a price for a ticker. */
export async function waitForPrice(page: Page, ticker: string) {
  await expect(page.getByTestId(`watchlist-price-${ticker}`)).toHaveText(/\d/, { timeout: 10_000 });
}
