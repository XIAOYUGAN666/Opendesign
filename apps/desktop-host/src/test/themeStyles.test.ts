import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync("src/index.css", "utf8");
const titleBar = readFileSync("src/shell/WindowTitleBar.tsx", "utf8");
const primarySidebar = readFileSync("src/shell/PrimarySidebar.tsx", "utf8");
const pluginSidebar = readFileSync(
  "src/plugins/PluginCatalogSidebar.tsx",
  "utf8",
);

describe("desktop theme style contract", () => {
  it("defines explicit chrome tokens and a class-controlled dark palette", () => {
    expect(css).toContain("--color-chrome: var(--chrome)");
    expect(css).toContain("--chrome: oklch(");
    expect(css).toMatch(/\.dark\s*\{/);
    expect(css).toContain("color-scheme: dark");
    expect(css).not.toContain("@media (prefers-color-scheme: dark)");
  });

  it("uses the chrome surface on the title and left navigation areas", () => {
    expect(titleBar).toContain("bg-chrome");
    expect(primarySidebar).toContain("bg-chrome");
    expect(pluginSidebar).toContain("bg-chrome");
  });
});
