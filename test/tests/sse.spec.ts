import { test, expect } from "@playwright/test";
import { execSync } from "node:child_process";

const CONTAINER = process.env.CONTAINER ?? "finally";

test("SSE reconnects after the server restarts", async ({ page }) => {
  test.setTimeout(90_000);
  await page.goto("/");
  const dot = page.getByTestId("connection-status");
  await expect(dot).toHaveAttribute("data-status", "open", { timeout: 10_000 });
  execSync(`docker stop ${CONTAINER}`);
  await expect(dot).not.toHaveAttribute("data-status", "open", { timeout: 15_000 });
  execSync(`docker start ${CONTAINER}`);
  await expect(dot).toHaveAttribute("data-status", "open", { timeout: 30_000 });
});
