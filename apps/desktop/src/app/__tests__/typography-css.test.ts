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
  test("maps font utilities to Next font variables without self-references", () => {
    const sans = readCustomProperty("--font-sans");
    const heading = readCustomProperty("--font-heading");
    const mono = readCustomProperty("--font-mono");

    expect(sans).toContain("var(--font-noto-sans-sc)");
    expect(sans).not.toContain("var(--font-sans)");
    expect(heading).toContain("var(--font-noto-sans-sc)");
    expect(heading).not.toContain("var(--font-heading)");
    expect(mono).toContain("var(--font-geist-mono)");
    expect(mono).toContain("var(--font-noto-sans-sc)");
    expect(mono).not.toContain("var(--font-mono)");
  });
});
