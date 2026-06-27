import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const root = resolve(import.meta.dirname, "../..");

describe("assistant-ui registry baseline", () => {
  it("keeps registry components local and excludes deprecated packages", () => {
    const pkg = JSON.parse(readFileSync(resolve(root, "package.json"), "utf8")) as {
      dependencies: Record<string, string | undefined>;
    };
    expect(pkg.dependencies["@assistant-ui/react"]).toBeDefined();
    expect(pkg.dependencies["@assistant-ui/react-langchain"]).toBeDefined();
    expect(pkg.dependencies["@assistant-ui/react-streamdown"]).toBeDefined();
    expect(pkg.dependencies["@assistant-ui/react-langgraph"]).toBeUndefined();
    expect(pkg.dependencies["@assistant-ui/react-markdown"]).toBeUndefined();
    expect(pkg.dependencies["assistant-stream"]).toBeUndefined();
    expect(pkg.dependencies["@assistant-ui/styles"]).toBeUndefined();
    expect(pkg.dependencies["@assistant-ui/react-ui"]).toBeUndefined();
    for (const file of ["thread.tsx", "tool-fallback.tsx", "model-selector.tsx"]) {
      expect(() => readFileSync(resolve(root, "src/components/assistant-ui", file), "utf8")).not.toThrow();
    }
  });
});
