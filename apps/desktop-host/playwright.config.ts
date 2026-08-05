import { defineConfig } from "@playwright/test";

const agentServerUrl = process.env.E2E_AGENT_SERVER_URL;

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL: "http://localhost:1420",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:1420",
    reuseExistingServer: !process.env.CI,
    env: {
      ...process.env,
      VITE_LANGGRAPH_API_URL: agentServerUrl ?? "",
      VITE_LANGGRAPH_ASSISTANT_ID: "agent",
    },
  },
});
