import { test, expect } from "@playwright/test";

test("heatmap and P&L chart render after a buy", async ({ page, request }) => {
  const r = await request.post("/api/portfolio/trade", { data: { ticker: "MSFT", quantity: 1, side: "buy" } });
  expect(r.ok()).toBeTruthy();
  const history = await (await request.get("/api/portfolio/history")).json();
  expect(history.length).toBeGreaterThan(0);
  await page.goto("/");
  await expect(page.getByTestId("heatmap-cell-MSFT")).toBeVisible();
  await expect(page.getByTestId("pnl-chart").locator("path.recharts-curve").first()).toBeVisible();
  await request.post("/api/portfolio/trade", { data: { ticker: "MSFT", quantity: 1, side: "sell" } });
});
