import { describe, expect, it } from "vitest";
import { DEFAULT_MODEL_ID, MODEL_OPTIONS, modelRunConfig } from "../assistant/modelCatalog";

describe("model catalog", () => {
  it("exposes only MVP allowlist models", () => {
    expect(MODEL_OPTIONS.map((model) => model.id)).toEqual([
      "openai:gpt-5.4-2026-03-05",
      "openai:gpt-5.4-mini-2026-03-17",
      "openai:gpt-5.4-nano-2026-03-17",
      "deepseek:deepseek-v4-flash",
      "deepseek:deepseek-v4-pro",
    ]);
    expect(DEFAULT_MODEL_ID).toBe("openai:gpt-5.4-mini-2026-03-17");
  });

  it("puts model and reasoning effort under LangGraph context", () => {
    expect(modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium")).toEqual({
      context: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
  });
});
