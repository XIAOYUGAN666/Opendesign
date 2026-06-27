import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";
import packageJson from "../../package.json";

const removedPaths = [
  "src/assistant/langGraphStream.ts",
  "src/assistant/langGraphThreads.ts",
  "src/assistant/" + "approval" + "Mode.ts",
  "src/assistant/" + "ApprovalModeSelector.tsx",
  "src/assistant/interrupts/" + "Governance" + "ApprovalPanel.tsx",
  "src/assistant/interrupts/interruptPayload.ts",
  "src/capabilities",
  "src/lib/capability" + "Manager.ts",
  "src/lib/capabilityRegistry.ts",
  "src/lib/tool" + "RuntimeState.ts",
];

const forbiddenTokens = [
  "@assistant-ui/react-" + "langgraph",
  "@assistant-ui/react-" + "markdown",
  "assistant-" + "stream",
  "useLangGraph" + "Runtime",
  "Governance" + "ApprovalPanel",
  "approval" + "Mode",
  "get_tool_runtime" + "_state",
  "get_capability" + "_registry",
  "set_runtime_tool" + "_enabled",
  "install" + "_provider",
  "start" + "_provider",
  "dyna" + "mic",
];

test("legacy frontend runtime and governance files are removed", () => {
  for (const path of removedPaths) {
    expect(existsSync(path)).toBe(false);
  }
});

test("desktop package no longer depends on legacy assistant runtime packages", () => {
  expect(packageJson.dependencies["@assistant-ui/react-" + "langgraph"]).toBeUndefined();
  expect(packageJson.dependencies["@assistant-ui/react-" + "markdown"]).toBeUndefined();
  expect(packageJson.dependencies["assistant-" + "stream"]).toBeUndefined();
});

test("current frontend source does not reference legacy governance surface", () => {
  const source = sourceFiles("src")
    .filter((path) => path !== "src/test/legacyFrontendRemoved.test.ts")
    .map((path) => readFileSync(path, "utf-8"))
    .join("\n");

  for (const token of forbiddenTokens) {
    expect(source).not.toContain(token);
  }
});

function sourceFiles(root: string): string[] {
  return readdirSync(root).flatMap((entry) => {
    const path = join(root, entry).replaceAll("\\", "/");
    const stat = statSync(path);
    if (stat.isDirectory()) {
      return sourceFiles(path);
    }
    return path.endsWith(".ts") || path.endsWith(".tsx") ? [path] : [];
  });
}
