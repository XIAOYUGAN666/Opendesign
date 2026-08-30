import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL: "http://localhost:1420",
    channel: "chrome",
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "pwsh -NoProfile -File start_workbench_e2e.ps1",
      cwd: "../backend/agent-server/tests/fixtures",
      url: "http://127.0.0.1:8123/ok",
      reuseExistingServer: false,
      env: { ...process.env, LANGSMITH_TRACING: "false" },
    },
    {
      command: "npm run dev:e2e",
      cwd: ".",
      url: "http://localhost:1420",
      reuseExistingServer: false,
      env: {
        ...process.env,
        VITE_E2E_AGENT_SERVER_URL: "http://127.0.0.1:8123",
      },
    },
  ],
});
