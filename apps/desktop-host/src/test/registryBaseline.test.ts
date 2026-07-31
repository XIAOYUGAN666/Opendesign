import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const root = resolve(import.meta.dirname, "../..");

describe("assistant-ui registry baseline", () => {
  it("keeps registry components local and excludes deprecated runtimes", () => {
    const pkg = JSON.parse(readFileSync(resolve(root, "package.json"), "utf8")) as {
      dependencies: Record<string, string | undefined>;
    };
    const legacyLangGraphPackage = "@assistant-ui/react-" + "langgraph";
    const legacyMarkdownPackage = "@assistant-ui/react-" + "markdown";
    const adapterTitleStreamPackage = "assistant-" + "stream";

    expect(pkg.dependencies["@assistant-ui/react"]).toBeDefined();
    expect(pkg.dependencies["@assistant-ui/react-langchain"]).toBeDefined();
    expect(pkg.dependencies["@assistant-ui/react-streamdown"]).toBeDefined();
    expect(pkg.dependencies[legacyLangGraphPackage]).toBeUndefined();
    expect(pkg.dependencies[legacyMarkdownPackage]).toBeUndefined();
    expect(pkg.dependencies[adapterTitleStreamPackage]).toBe("0.3.24");
    expect(pkg.dependencies["@assistant-ui/styles"]).toBeUndefined();
    expect(pkg.dependencies["@assistant-ui/react-ui"]).toBeUndefined();
    for (const file of ["thread.tsx", "tool-fallback.tsx", "model-selector.tsx"]) {
      expect(() => readFileSync(resolve(root, "src/components/assistant-ui", file), "utf8")).not.toThrow();
    }
  });
});
