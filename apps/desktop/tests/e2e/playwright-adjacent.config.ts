import { defineConfig } from "@playwright/test";
import path from "node:path";

const port = "3197";
export default defineConfig({
  testDir: ".",
  testMatch: "composer-adjacent-references.spec.ts",
  workers: 1,
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    channel: "chrome",
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "pwsh -NoProfile -File start_workspace_preflight_e2e.ps1",
      cwd: "../../../backend/agent-server/tests/fixtures",
      url: "http://127.0.0.1:8123/ok",
      reuseExistingServer: false,
      env: {
        ...process.env,
        E2E_FRONTEND_PORT: port,
        LANGSMITH_TRACING: "false",
      },
    },
    {
      command: `pnpm run dev:e2e --webpack --port ${port}`,
      cwd: "../..",
      url: `http://127.0.0.1:${port}`,
      reuseExistingServer: false,
      timeout: 180_000,
      env: {
        ...process.env,
        COMPOSER_E2E_TSCONFIG: "tests/e2e/tsconfig-adjacent.json",
        NEXT_FONT_GOOGLE_MOCKED_RESPONSES: path.resolve(
          "tests/e2e/fixtures/composer-font-mock.cjs",
        ),
        NEXT_DIST_DIR: ".next/e2e-adjacent-ref2",
        NEXT_PUBLIC_E2E: "1",
        NEXT_PUBLIC_SKILL_E2E_FIXTURE: "1",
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
