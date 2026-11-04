import { test as base, expect } from "@playwright/test";
import { createRequire } from "node:module";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const fixtureDirectory = path.dirname(fileURLToPath(import.meta.url));
const desktop = path.resolve(fixtureDirectory, "../../..");
const requireFromDesktop = createRequire(path.join(desktop, "package.json"));
type Bundle = {
  webpack: ((
    config: object,
    callback: (
      error: Error | null,
      stats?: { hasErrors(): boolean; toString(options: object): string },
    ) => void,
  ) => void) & { DefinePlugin: new (options: object) => object };
};
export const test = base.extend<
  { mountCase: (caseId: string) => Promise<void> },
  { componentBundle: string }
>({
  componentBundle: [
    async ({}, provide) => {
      const owned = await mkdtemp(path.join(tmpdir(), "ads-components-e2e-"));
      try {
        const { webpack } = requireFromDesktop(
          "next/dist/compiled/webpack/webpack",
        ) as Bundle;
        await new Promise<void>((resolve, reject) =>
          webpack(
            {
              mode: "production",
              target: "web",
              devtool: false,
              optimization: { minimize: false },
              entry: path.join(fixtureDirectory, "design-system-cases.tsx"),
              output: {
                path: owned,
                filename: "cases.js",
                library: { name: "__adsCases", type: "window" },
              },
              plugins: [
                new webpack.DefinePlugin({
                  "process.env.NODE_ENV": JSON.stringify("production"),
                }),
              ],
              resolve: {
                extensions: [".tsx", ".ts", ".js", ".json"],
                alias: { "@": path.join(desktop, "src") },
              },
              module: {
                rules: [
                  {
                    test: /\.tsx?$/u,
                    use: path.join(
                      desktop,
                      "tests/native/typescript-loader.cjs",
                    ),
                  },
                  {
                    test: /\.css$/u,
                    use: path.join(desktop, "tests/native/css-loader.cjs"),
                  },
                ],
              },
            },
            (error, stats) =>
              error || stats?.hasErrors()
                ? reject(
                    error ??
                      new Error(stats?.toString({ all: false, errors: true })),
                  )
                : resolve(),
          ),
        );
        await provide(await readFile(path.join(owned, "cases.js"), "utf8"));
      } finally {
        // mkdtemp is the sole source of this path; remove only this worker's own directory.
        if (
          path.dirname(owned) !== tmpdir() ||
          !path.basename(owned).startsWith("ads-components-e2e-")
        )
          throw new Error("Fixture ownership mismatch");
        await rm(owned, { recursive: true, force: true });
      }
    },
    { scope: "worker" },
  ],
  mountCase: async ({ page, componentBundle }, provide) => {
    await page.goto("/", { waitUntil: "networkidle" });
    await page.addScriptTag({ content: componentBundle });
    await provide(async (caseId) => {
      await page.evaluate((id) => {
        const host = document.createElement("section");
        host.dataset.testid = "real-components";
        Object.assign(host.style, {
          position: "fixed",
          inset: "40px 0 0",
          zIndex: "35",
          padding: "16px",
          overflow: "auto",
          background: "var(--ds-surface)",
          display: "flex",
          flexWrap: "wrap",
          alignContent: "start",
          gap: "16px",
        });
        document.body.append(host);
        const browser = window as unknown as {
          __adsCases: { mountCase(host: HTMLElement, id: string): () => void };
          __unmountAds?: () => void;
        };
        browser.__unmountAds = browser.__adsCases.mountCase(host, id);
      }, caseId);
      await expect(page.getByTestId("real-components")).toBeVisible();
    });
    await page.evaluate(() => {
      (window as unknown as { __unmountAds?: () => void }).__unmountAds?.();
      document.querySelector('[data-testid="real-components"]')?.remove();
    });
  },
});
export { expect };
