import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e/compatibility",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3001",
    channel: "chrome",
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: {
    command:
      "pnpm exec next dev tests/fixtures/phase0-interrupt-ui --hostname 127.0.0.1 --port 3001",
    cwd: ".",
    url: "http://127.0.0.1:3001",
    reuseExistingServer: false,
    env: {
      ...process.env,
      NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL:
        process.env.NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL!,
      NEXT_PUBLIC_PHASE0_UI_TOKEN: process.env.NEXT_PUBLIC_PHASE0_UI_TOKEN!,
    },
  },
});
