import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const GLOBAL_CSS = readFileSync(
  resolve(process.cwd(), "src/app/globals.css"),
  "utf8",
);

function readCustomProperty(name: string): string {
  const escapedName = name.replace(/[.*+?^${}()|[\]\\]/gu, "\\$&");
  const match = GLOBAL_CSS.match(
    new RegExp(`${escapedName}\\s*:\\s*([^;]+);`, "u"),
  );

  if (!match) {
    throw new Error(`Missing CSS custom property: ${name}`);
  }

  return match[1].trim();
}

describe("Desktop typography CSS contract", () => {
  test("maps font utilities to official ADS font families without self-references", () => {
    const sans = readCustomProperty("--font-sans");
    const heading = readCustomProperty("--font-heading");
    const mono = readCustomProperty("--font-mono");

    expect(sans).toBe("var(--ds-font-family-body)");
    expect(sans).not.toContain("var(--font-sans)");
    expect(heading).toBe("var(--ds-font-family-heading)");
    expect(heading).not.toContain("var(--font-heading)");
    expect(mono).toBe("var(--ds-font-family-code)");
    expect(mono).not.toContain("var(--font-mono)");
  });

  test("loads the shared foundation and font styles instead of maintaining a parallel palette", () => {
    expect(GLOBAL_CSS).toContain(
      '@import "../styles/foundations.generated.css"',
    );
    expect(GLOBAL_CSS).toContain('@import "../styles/fonts.css"');
    expect(GLOBAL_CSS).not.toMatch(/--font-(?:noto-sans-sc|geist-mono)/u);
    expect(readCustomProperty("--background")).toBe("var(--ds-surface)");
    expect(readCustomProperty("--ring")).toBe("var(--ds-border-focused)");
    expect(readCustomProperty("--selection-surface")).toBe(
      "var(--ds-background-selected)",
    );
  });
});
