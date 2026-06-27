import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

function escaped(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

describe("thread copy", () => {
  it("is localized for MVP", () => {
    const source = readFileSync("src/components/assistant-ui/thread.tsx", "utf-8");
    for (const text of [
      "How can I help you today?",
      "Send a message...",
      "Copy",
      "Cancel",
      "Update",
      "Export as Markdown",
    ]) {
      const textPattern = escaped(text);
      expect(source).not.toMatch(
        new RegExp(`(["'\`])${textPattern}\\1|>${textPattern}\\s*<`),
      );
    }
  });
});
