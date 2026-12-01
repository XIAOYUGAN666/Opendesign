import { defineConfig } from "@playwright/test";

const knowledgeFixture = process.env.KNOWLEDGE_E2E_FIXTURE === "1";
const taskEndFixture = process.env.TASK_END_E2E_FIXTURE === "1";
const userInputFixture = process.env.USER_INPUT_E2E_FIXTURE === "1";
if (
  [knowledgeFixture, taskEndFixture, userInputFixture].filter(Boolean).length >
  1
)
  throw new Error("Choose one browser fixture");
const frontendPort = process.env.E2E_FRONTEND_PORT ?? "3000";

export default defineConfig({
  testDir: "./tests/e2e",
  outputDir: process.env.E2E_OUTPUT_DIR ?? "test-results",
  testMatch: userInputFixture
    ? ["user-input.spec.ts"]
    : knowledgeFixture
      ? [
          "knowledge-subagent.spec.ts",
          "subagent-sidebar.spec.ts",
          "knowledge-ingestion.spec.ts",
          "knowledge-management.spec.ts",
          "knowledge-reader.spec.ts",
        ]
      : undefined,
  testIgnore: [
    "browser-development.spec.ts",
    "compatibility/**",
    ...(knowledgeFixture
      ? []
      : ["knowledge-subagent.spec.ts", "subagent-sidebar.spec.ts"]),
  ],
  // The deterministic LangGraph fixture owns process-global marker state and
  // must not be shared by concurrent browser specs.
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
      command: userInputFixture
        ? "pwsh -NoProfile -File start_workspace_preflight_e2e.ps1 -UserInputFixture"
        : taskEndFixture
          ? "pwsh -NoProfile -File start_workspace_preflight_e2e.ps1 -TaskEndFixture"
          : knowledgeFixture
            ? "pwsh -NoProfile -File start_workspace_preflight_e2e.ps1 -KnowledgeFixture"
            : "pwsh -NoProfile -File start_workspace_preflight_e2e.ps1",
      cwd: "../backend/tests/fixtures",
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
        NEXT_DIST_DIR: process.env.NEXT_DIST_DIR ?? ".next/e2e",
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
