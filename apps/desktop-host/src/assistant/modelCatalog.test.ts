import { describe, expect, it } from "vitest";
import { INITIAL_MODEL_ID, MODEL_OPTIONS, isModelId, modelRunConfig } from "./modelCatalog";

describe("model catalog", () => {
  it("exposes only MVP allowlist models", () => {
    expect(MODEL_OPTIONS.map((model) => model.id)).toEqual([
      "openai:gpt-5.4-2026-03-05",
      "openai:gpt-5.4-mini-2026-03-17",
      "openai:gpt-5.4-nano-2026-03-17",
      "deepseek:deepseek-v4-flash",
      "deepseek:deepseek-v4-pro",
    ]);
    expect(isModelId(["dyna", "mic"].join(""))).toBe(false);
    expect(INITIAL_MODEL_ID).toBe("deepseek:deepseek-v4-flash");
  });

  it("maps selector values to LangGraph context", () => {
    const config = modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium");

    expect(config).toEqual({
      context: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
    expect(Object.keys(config)).toEqual(["context"]);
    expect((config as { custom?: unknown }).custom).toEqual({
      context: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
  });
});
