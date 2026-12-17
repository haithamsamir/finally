import { test, expect } from "@playwright/test";

test("mock chat buy executes trade inline and persists after reload", async ({ page }) => {
  await page.goto("/");
  const marker = `buy now ${Date.now()}`;
  await page.getByTestId("chat-input").fill(marker);
  await page.getByTestId("chat-send").click();
  await expect(page.getByText("Buying 1 share of AAPL.").last()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("chat-action").last()).toHaveAttribute("data-status", "executed");
  await expect(page.getByTestId("position-row-AAPL")).toBeVisible();
  await page.reload();
  await expect(page.getByText(marker)).toBeVisible();
});
