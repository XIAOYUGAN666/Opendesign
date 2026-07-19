import { afterEach, describe, expect, it, vi } from "vitest";
import {
  INITIAL_MODEL_ID,
  MODEL_OPTIONS,
  agentRuntimeContextFromRunConfig,
  isModelId,
  modelRunConfig,
} from "@/assistant/modelCatalog";

describe("model catalog", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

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

  it("keeps model catalog entries free of selector subtitles", () => {
    expect(MODEL_OPTIONS.every((model) => !("description" in model))).toBe(true);
  });

  it("maps selector values and the operating system IANA time zone to flat assistant-ui custom config", () => {
    vi.spyOn(Intl, "DateTimeFormat").mockReturnValue({
      resolvedOptions: () => ({ timeZone: "Asia/Shanghai" }),
    } as Intl.DateTimeFormat);

    const config = modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium");

    expect(config).toEqual({
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        user_time_zone: "Asia/Shanghai",
      },
    });
    expect(Object.keys(config)).toEqual(["custom"]);
    expect((config as { custom?: unknown }).custom).toEqual({
      model: "openai:gpt-5.4-mini-2026-03-17",
      reasoning_effort: "medium",
      user_time_zone: "Asia/Shanghai",
    });
  });

  it("keeps approval mode in the flat Runtime Context allowlist", () => {
    const config = modelRunConfig(
      "openai:gpt-5.4-mini-2026-03-17",
      "medium",
      true,
      "skip",
    );

    expect(config.custom).toMatchObject({
      model: "openai:gpt-5.4-mini-2026-03-17",
      reasoning_effort: "medium",
      web_search_enabled: true,
      approval_mode: "skip",
    });
    expect(
      agentRuntimeContextFromRunConfig({
        custom: { model: "deepseek:deepseek-v4-flash", approval_mode: "invalid" },
      }),
    ).toEqual({ model: "deepseek:deepseek-v4-flash" });
  });

  it("omits the user time zone when the operating system does not provide one", () => {
    vi.spyOn(Intl, "DateTimeFormat").mockReturnValue({
      resolvedOptions: () => ({}),
    } as Intl.DateTimeFormat);

    expect(modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium")).toEqual({
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
  });

  it("exposes provider-specific reasoning efforts", () => {
    const effortsFor = (modelId: string) =>
      MODEL_OPTIONS.find((model) => model.id === modelId)?.efforts?.map(
        (effort) => effort.id,
      );

    expect(effortsFor("openai:gpt-5.4-nano-2026-03-17")).toEqual([
      "none",
      "low",
      "medium",
      "high",
      "xhigh",
    ]);
    expect(effortsFor("deepseek:deepseek-v4-flash")).toEqual(["high", "max"]);
    expect(effortsFor("deepseek:deepseek-v4-pro")).toEqual(["high", "max"]);
  });
});
