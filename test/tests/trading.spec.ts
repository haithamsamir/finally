import { test, expect } from "@playwright/test";
import { readNumber, sellAll, waitForPrice } from "./helpers";

test.beforeEach(async ({ request }) => sellAll(request));

async function trade(page, ticker: string, qty: string, side: "buy" | "sell") {
  await page.getByTestId("trade-ticker").fill(ticker);
  await page.getByTestId("trade-quantity").fill(qty);
  await page.getByTestId(`trade-${side}`).click();
}

test("buy shares: cash decreases, position appears", async ({ page }) => {
  await page.goto("/");
  await waitForPrice(page, "AAPL");
  const cash = await readNumber(page, "cash-balance");
  await trade(page, "AAPL", "2", "buy");
  await expect(page.getByTestId("position-row-AAPL")).toBeVisible();
  await expect.poll(() => readNumber(page, "cash-balance")).toBeLessThan(cash);
});

test("sell shares: partial then full", async ({ page }) => {
  await page.goto("/");
  await waitForPrice(page, "AAPL");
  await trade(page, "AAPL", "3", "buy");
  await expect(page.getByTestId("position-row-AAPL")).toBeVisible();
  const cash = await readNumber(page, "cash-balance");
  await trade(page, "AAPL", "1", "sell");
  await expect.poll(() => readNumber(page, "cash-balance")).toBeGreaterThan(cash);
  await expect(page.getByTestId("position-row-AAPL")).toBeVisible();
  await trade(page, "AAPL", "2", "sell");
  await expect(page.getByTestId("position-row-AAPL")).toHaveCount(0);
});

test("overselling shows an inline error", async ({ page }) => {
  await page.goto("/");
  await waitForPrice(page, "AAPL");
  await trade(page, "AAPL", "5", "sell");
  await expect(page.getByTestId("trade-error")).toBeVisible();
});
