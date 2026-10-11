import { defineConfig } from "@playwright/test";

const frontendPort = process.env.E2E_FRONTEND_PORT ?? "3000";

export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: [
    "approval-presentation.spec.ts",
    "browser-development.spec.ts",
    "permission-profile.spec.ts",
    "plugin-management.spec.ts",
    "skill-catalog.spec.ts",
    "workspace-execution.spec.ts",
    "workspace-preflight.spec.ts",
    "tool-activity.spec.ts",
  ],
  testIgnore: "compatibility/**",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    channel: "chrome",
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "pwsh -NoProfile -File start_workspace_execution_e2e.ps1",
      cwd: "../backend/agent-server/tests/fixtures",
      url: "http://127.0.0.1:8123/ok",
      reuseExistingServer: false,
      env: { ...process.env, LANGSMITH_TRACING: "false" },
    },
    {
      command: `pnpm run dev:e2e --port ${frontendPort}`,
      cwd: ".",
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: false,
      env: {
        ...process.env,
        NEXT_PUBLIC_E2E: "1",
        NEXT_PUBLIC_E2E_AGENT_SERVER_URL: "http://127.0.0.1:8123",
        NEXT_PUBLIC_E2E_AGENT_SERVER_TOKEN: "browser-development-access-token",
        NEXT_PUBLIC_E2E_API_SERVER_URL: "http://127.0.0.1:8124",
        NEXT_PUBLIC_E2E_API_PUBLIC_TOKEN: "e".repeat(64),
        NEXT_DIST_DIR: ".next/browser-e2e",
        NEXT_PUBLIC_SKILL_E2E_FIXTURE: "1",
        NEXT_PUBLIC_BROWSER_DEV: "1",
        NEXT_PUBLIC_BROWSER_AGENT_SERVER_URL: "http://127.0.0.1:8123",
        NEXT_PUBLIC_BROWSER_AGENT_SERVER_TOKEN:
          "browser-development-access-token",
        NEXT_PUBLIC_BROWSER_API_SERVER_URL: "http://127.0.0.1:8124",
        NEXT_PUBLIC_BROWSER_API_PUBLIC_TOKEN:
          "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
        TAURI_DEV_HOST: "127.0.0.1",
      },
    },
  ],
});
