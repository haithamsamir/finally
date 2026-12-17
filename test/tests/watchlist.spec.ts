import { test, expect } from "@playwright/test";

test("add and remove a ticker", async ({ page, request }) => {
  await request.delete("/api/watchlist/PYPL");
  await page.goto("/");
  await page.getByTestId("watchlist-add-input").fill("pypl");
  await page.getByTestId("watchlist-add-button").click();
  await expect(page.getByTestId("watchlist-row-PYPL")).toBeVisible();
  await expect(page.getByTestId("watchlist-price-PYPL")).toHaveText(/\d/, { timeout: 10_000 });
  await page.getByTestId("watchlist-remove-PYPL").click({ force: true });
  await expect(page.getByTestId("watchlist-row-PYPL")).toHaveCount(0);
});
