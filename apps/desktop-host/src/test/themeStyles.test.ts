import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync("src/index.css", "utf8");
const assistantShell = readFileSync("src/assistant/AssistantShell.tsx", "utf8");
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

  it("keeps the light chrome surfaces near white with a restrained cool tint", () => {
    expect(css).toContain("--chrome: oklch(0.982 0.005 248)");
    expect(css).toContain("--chrome-muted: oklch(0.945 0.006 248)");
  });

  it("uses the chrome surface on the title and left navigation areas", () => {
    expect(titleBar).toContain("bg-chrome");
    expect(primarySidebar).toContain("bg-chrome");
    expect(pluginSidebar).toContain("bg-chrome");
  });

  it("draws the workspace separation on its rounded outer edge", () => {
    expect(assistantShell).toContain(
      'className="app-body bg-chrome [&_.primary-sidebar]:border-r-0 flex min-h-0 flex-1 overflow-hidden"',
    );
    expect(assistantShell).toContain(
      'className="min-w-0 flex-1 overflow-hidden rounded-tl-2xl border-border border-l border-t bg-background"',
    );
  });
});
