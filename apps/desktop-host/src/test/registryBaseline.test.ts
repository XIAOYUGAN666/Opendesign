import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const root = resolve(import.meta.dirname, "../..");

describe("assistant-ui registry baseline", () => {
  it("keeps registry components local and excludes deprecated packages", () => {
    const pkg = readFileSync(resolve(root, "package.json"), "utf8");
    expect(pkg).toContain('"@assistant-ui/react"');
    expect(pkg).toContain('"@assistant-ui/react-langgraph"');
    expect(pkg).not.toContain("@assistant-ui/styles");
    expect(pkg).not.toContain("@assistant-ui/react-ui");
    for (const file of ["thread.tsx", "tool-fallback.tsx", "model-selector.tsx"]) {
      expect(() => readFileSync(resolve(root, "src/components/assistant-ui", file), "utf8")).not.toThrow();
    }
  });
});
