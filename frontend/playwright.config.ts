import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 45000,
  use: {
    baseURL: process.env.RELAY_TEST_URL || "http://127.0.0.1:3000",
    launchOptions: { executablePath: process.env.RELAY_CHROMIUM },
    screenshot: "only-on-failure",
    viewport: { width: 1440, height: 900 },
  },
});
