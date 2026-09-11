import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  testIgnore: ["browser-development.spec.ts", "compatibility/**"],
  // The deterministic LangGraph fixture owns process-global marker state and
  // must not be shared by concurrent browser specs.
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3000",
    channel: "chrome",
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "pwsh -NoProfile -File start_project_preflight_e2e.ps1",
      cwd: "../backend/agent-server/tests/fixtures",
      url: "http://127.0.0.1:8123/ok",
      reuseExistingServer: false,
      env: { ...process.env, LANGSMITH_TRACING: "false" },
    },
    {
      command: "pnpm run dev:e2e",
      cwd: ".",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: false,
      env: {
        ...process.env,
        NEXT_PUBLIC_E2E: "1",
        NEXT_PUBLIC_E2E_AGENT_SERVER_URL: "http://127.0.0.1:8123",
        NEXT_PUBLIC_E2E_AGENT_SERVER_TOKEN: "e2e-development-access-token",
        NEXT_PUBLIC_E2E_API_SERVER_URL: "http://127.0.0.1:8124",
        NEXT_PUBLIC_E2E_API_PUBLIC_TOKEN:
          "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
        NEXT_PUBLIC_BROWSER_DEV: "1",
        TAURI_DEV_HOST: "127.0.0.1",
      },
    },
  ],
});
