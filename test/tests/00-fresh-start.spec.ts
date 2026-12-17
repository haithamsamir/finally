import { test, expect } from "@playwright/test";
import { waitForPrice } from "./helpers";

const DEFAULTS = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "JPM", "V", "NFLX"];

test("health endpoint", async ({ request }) => {
  expect(await (await request.get("/api/health")).json()).toEqual({ status: "ok" });
});

test("default watchlist, cash and streaming prices", async ({ page, request }) => {
  for (const t of DEFAULTS) await request.post("/api/watchlist", { data: { ticker: t } });
  await page.goto("/");
  for (const t of DEFAULTS) await expect(page.getByTestId(`watchlist-row-${t}`)).toBeVisible();
  await expect(page.getByTestId("cash-balance")).toHaveText(/\$[\d,]+\.\d{2}/);
  await expect(page.getByTestId("connection-status")).toHaveAttribute("data-status", "open", { timeout: 10_000 });
  await waitForPrice(page, "AAPL");
  const first = await page.getByTestId("watchlist-price-AAPL").textContent();
  await expect(page.getByTestId("watchlist-price-AAPL")).not.toHaveText(first!, { timeout: 10_000 });
});

test("fresh database starts with $10,000 cash", async ({ request }) => {
  test.skip(process.env.FRESH_DB !== "true", "only meaningful against a fresh volume");
  const p = await (await request.get("/api/portfolio")).json();
  expect(p.cash_balance).toBe(10000);
  expect(p.positions).toEqual([]);
});
