import { afterEach, describe, expect, it, vi } from "vitest";
import {
  INITIAL_MODEL_ID,
  MODEL_OPTIONS,
  THREAD_MODEL_KEY,
  THREAD_WEB_SEARCH_KEY,
  agentRunConfig,
  agentRuntimeContextFromRunConfig,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
} from "../assistant/modelCatalog";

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
    expect(INITIAL_MODEL_ID).toBe("deepseek:deepseek-v4-flash");
  });

  it("puts model and reasoning effort under flat assistant-ui custom config", () => {
    expect(
      modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium").custom,
    ).toMatchObject({
      model: "openai:gpt-5.4-mini-2026-03-17",
      reasoning_effort: "medium",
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

  it("serializes only the strict runtime context fields and reads the operating system time zone", () => {
    vi.spyOn(Intl, "DateTimeFormat").mockReturnValue({
      resolvedOptions: () => ({ timeZone: "Asia/Shanghai" }),
    } as Intl.DateTimeFormat);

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
        web_search_enabled: true,
        user_time_zone: "Asia/Shanghai",
      },
    });

    expect(
      agentRunConfig({
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        user_time_zone: "Asia/Shanghai",
        webSearchEnabled: false,
      }),
    ).toEqual({
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        user_time_zone: "Asia/Shanghai",
      },
    });
  });

  it("extracts only model, reasoning, strict web search, and time zone from assistant-ui run config", () => {
    vi.spyOn(Intl, "DateTimeFormat").mockReturnValue({
      resolvedOptions: () => ({ timeZone: "Europe/Berlin" }),
    } as Intl.DateTimeFormat);

    const config = modelRunConfig(
      "openai:gpt-5.4-2026-03-05",
      "high",
      true,
    );

    expect(agentRuntimeContextFromRunConfig(config)).toEqual({
      model: "openai:gpt-5.4-2026-03-05",
      reasoning_effort: "high",
      web_search_enabled: true,
      user_time_zone: "Europe/Berlin",
    });
    expect(webSearchEnabledFromRunConfig(config)).toBe(true);
  });

  it("does not read legacy, nested, or UI-only run config fields", () => {
    expect(
      agentRuntimeContextFromRunConfig({
        custom: {
          context: {
            model: "openai:gpt-5.4-2026-03-05",
            reasoning_effort: "high",
            web_search_enabled: true,
          },
        },
      }),
    ).toEqual({});

    expect(
      agentRuntimeContextFromRunConfig({
        context: {
          model: "openai:gpt-5.4-2026-03-05",
          reasoning_effort: "high",
          web_search_enabled: true,
        },
      }),
    ).toEqual({});
    expect(
      webSearchEnabledFromRunConfig({
        custom: {
          context: {
            web_search_enabled: true,
          },
        },
      }),
    ).toBe(false);

    expect(
      agentRuntimeContextFromRunConfig({
        custom: {
          active_document_id: "rfem-model-1",
          current_provider: "rfem",
          selection_summary: "beam B-12",
          workspace_id: "workspace-1",
          feature_flags: ["web_search"],
          web_search_enabled: "true",
          user_time_zone: 8,
        },
      }),
    ).toEqual({});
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
