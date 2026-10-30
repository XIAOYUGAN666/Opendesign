import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const port = process.env.E2E_FRONTEND_PORT ?? "3018";

export default defineConfig({
  ...base,
  testMatch: ["tool-activity.spec.ts", "responses-reasoning-live.spec.ts"],
  use: { ...base.use, baseURL: `http://127.0.0.1:${port}` },
  webServer: (Array.isArray(base.webServer) ? base.webServer : []).map(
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
