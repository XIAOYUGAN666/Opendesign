import { describe, expect, it } from "vitest";
import { DEFAULT_MODEL_ID, MODEL_OPTIONS, modelRunConfig } from "../assistant/modelCatalog";

describe("model catalog", () => {
  it("exposes Auto plus five concrete models", () => {
    expect(MODEL_OPTIONS.map((model) => model.id)).toEqual([
      "dynamic",
      "openai:gpt-5.4-2026-03-05",
      "openai:gpt-5.4-mini-2026-03-17",
      "openai:gpt-5.4-nano-2026-03-17",
      "deepseek:deepseek-v4-flash",
      "deepseek:deepseek-v4-pro",
    ]);
    expect(DEFAULT_MODEL_ID).toBe("dynamic");
  });

  it("puts modelName under composer custom context", () => {
    expect(modelRunConfig("deepseek:deepseek-v4-pro")).toEqual({
      custom: { context: { modelName: "deepseek:deepseek-v4-pro" } },
    });
  });
});
