import { describe, expect, it } from "vitest";
import {
  INITIAL_MODEL_ID,
  MODEL_OPTIONS,
  THREAD_MODEL_KEY,
  THREAD_WEB_SEARCH_KEY,
  WEB_SEARCH_FEATURE_FLAG,
  agentRunConfig,
  agentRuntimeContextFromRunConfig,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
} from "../assistant/modelCatalog";

describe("model catalog", () => {
  it("exposes only MVP allowlist models", () => {
    expect(MODEL_OPTIONS.map((model) => model.id)).toEqual([
      "openai:gpt-5.4-2026-03-05",
      "openai:gpt-5.4-mini-2026-03-17",
      "openai:gpt-5.4-nano-2026-03-17",
      "deepseek:deepseek-v4-flash",
      "deepseek:deepseek-v4-pro",
    ]);
    expect(INITIAL_MODEL_ID).toBe("deepseek:deepseek-v4-flash");
  });

  it("puts model and reasoning effort under flat assistant-ui custom config", () => {
    expect(modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium")).toEqual({
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
  });

  it("keeps reasoning efforts specific to each provider model", () => {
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

  it("adds web search as a runtime feature flag only when enabled", () => {
    expect(
      agentRunConfig({
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        webSearchEnabled: true,
      }),
    ).toEqual({
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        feature_flags: [WEB_SEARCH_FEATURE_FLAG],
      },
    });

    expect(
      agentRunConfig({
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        webSearchEnabled: false,
      }),
    ).toEqual({
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
  });

  it("extracts model, reasoning, and search state from assistant-ui run config", () => {
    const config = modelRunConfig(
      "openai:gpt-5.4-2026-03-05",
      "high",
      true,
    );

    expect(agentRuntimeContextFromRunConfig(config)).toEqual({
      model: "openai:gpt-5.4-2026-03-05",
      reasoning_effort: "high",
      feature_flags: [WEB_SEARCH_FEATURE_FLAG],
    });
    expect(webSearchEnabledFromRunConfig(config)).toBe(true);
  });

  it("does not read legacy nested or top-level context run config", () => {
    expect(
      agentRuntimeContextFromRunConfig({
        custom: {
          context: {
            model: "openai:gpt-5.4-2026-03-05",
            reasoning_effort: "high",
            feature_flags: [WEB_SEARCH_FEATURE_FLAG],
          },
        },
      }),
    ).toEqual({});

    expect(
      agentRuntimeContextFromRunConfig({
        context: {
          model: "openai:gpt-5.4-2026-03-05",
          reasoning_effort: "high",
          feature_flags: [WEB_SEARCH_FEATURE_FLAG],
        },
      }),
    ).toEqual({});
    expect(
      webSearchEnabledFromRunConfig({
        custom: {
          context: {
            feature_flags: [WEB_SEARCH_FEATURE_FLAG],
          },
        },
      }),
    ).toBe(false);
  });

  it("reads thread custom keys for model and search persistence", () => {
    const custom = {
      [THREAD_MODEL_KEY]: "deepseek:deepseek-v4-pro",
      [THREAD_WEB_SEARCH_KEY]: true,
    };

    expect(modelFromThreadCustom(custom)).toBe("deepseek:deepseek-v4-pro");
    expect(webSearchEnabledFromThreadCustom(custom)).toBe(true);
  });
});
