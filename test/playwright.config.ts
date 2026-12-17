import { defineConfig } from "@playwright/test";

/** E2E suite run from the host against the app container (LLM_MOCK=true). */
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 30_000,
  use: { baseURL: process.env.BASE_URL ?? "http://localhost:8000", trace: "retain-on-failure" },
});
