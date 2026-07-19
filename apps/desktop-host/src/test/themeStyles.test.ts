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

  it("wires independent UI and code font tokens", () => {
    expect(css).toContain('@import "@fontsource-variable/noto-sans-sc/index.css"');
    expect(css).toContain(
      '@import "@fontsource-variable/jetbrains-mono/index.css"',
    );
    expect(css).toContain("--font-sans: var(--font-ui)");
    expect(css).toContain("--font-mono: var(--font-code)");
    expect(css).toContain('html[data-ui-font="noto-sans-sc"]');
    expect(css).toContain('html[data-ui-font="microsoft-yahei-ui"]');
    expect(css).toContain('html[data-ui-font="dengxian"]');
    expect(css).toContain('html[data-code-font="cascadia-mono"]');
    expect(css).toContain('html[data-code-font="consolas"]');
    expect(css).toContain('html[data-code-font="jetbrains-mono"]');
    expect(css).toMatch(/code,\s*kbd,\s*samp,\s*pre\s*\{/);
    expect(css).toContain("font-family: var(--font-code)");
  });
});
