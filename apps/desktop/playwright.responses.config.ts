import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const port = process.env.E2E_FRONTEND_PORT ?? "3018";
const webTools = process.env.WEB_TOOLS_E2E === "1";

if (webTools) {
  for (const name of [
    "NEXT_PUBLIC_E2E_AGENT_SERVER_URL",
    "NEXT_PUBLIC_E2E_API_SERVER_URL",
  ]) {
    const url = new URL(process.env[name] ?? "");
    if (
      url.protocol !== "http:" ||
      url.hostname !== "127.0.0.1" ||
      !url.port ||
      url.username ||
      url.password ||
      url.pathname !== "/" ||
      url.search ||
      url.hash
    )
      throw new Error(
        "Web acceptance requires owned loopback public endpoints",
      );
  }
  if (
    !process.env.NEXT_PUBLIC_E2E_AGENT_SERVER_TOKEN ||
    !process.env.NEXT_PUBLIC_E2E_API_PUBLIC_TOKEN ||
    !process.env.NEXT_DIST_DIR
  )
    throw new Error("Web acceptance public client credentials are required");
}

export default defineConfig({
  ...base,
  testMatch: webTools
    ? ["web-search.spec.ts"]
    : [
        "tool-activity.spec.ts",
        "responses-reasoning-live.spec.ts",
        "web-search.spec.ts",
      ],
  ...(webTools ? { maxFailures: 1 } : {}),
  use: {
    ...base.use,
    baseURL: `http://127.0.0.1:${port}`,
    ...(webTools ? { trace: "on" as const, actionTimeout: 15_000 } : {}),
  },
  webServer: webTools
    ? [
        {
          command: `pnpm run dev:e2e --port ${port}`,
          cwd: ".",
          url: `http://127.0.0.1:${port}`,
          timeout: 180_000,
          reuseExistingServer: false,
          stdout: "pipe",
          env: {
            ...process.env,
            NEXT_PUBLIC_E2E: "1",
            NEXT_PUBLIC_BROWSER_DEV: "1",
            NEXT_TELEMETRY_DISABLED: "1",
          },
        },
      ]
    : (Array.isArray(base.webServer) ? base.webServer : []).map(
        (server, index) =>
          index === 1
            ? {
                ...server,
                command: `pnpm run dev:e2e --port ${port} --webpack`,
                url: `http://127.0.0.1:${port}`,
                timeout: 180_000,
                env: {
                  ...server.env,
                  NEXT_DIST_DIR: ".next/e2e-reasoning-webpack",
                },
              }
            : { ...server, env: { ...server.env, E2E_FRONTEND_PORT: port } },
      ),
});
