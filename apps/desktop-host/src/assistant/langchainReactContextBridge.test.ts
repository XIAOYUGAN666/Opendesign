import { describe, expect, it } from "vitest";
import { promoteRuntimeContextSubmitOptions } from "./langchainReactContextBridge";

describe("LangChain runtime context bridge", () => {
  it("promotes assistant-ui custom context to LangGraph runtime context", () => {
    expect(
      promoteRuntimeContextSubmitOptions({
        config: {
          configurable: {
            context: {
              model: "deepseek:deepseek-v4-flash",
            },
          },
        },
      }),
    ).toEqual({
      context: {
        model: "deepseek:deepseek-v4-flash",
      },
    });
  });

  it("preserves unrelated submit options while removing only the bridge field", () => {
    expect(
      promoteRuntimeContextSubmitOptions({
        metadata: { source: "test" },
        config: {
          tags: ["manual"],
          configurable: {
            context: {
              model: "openai:gpt-5.4-mini-2026-03-17",
              reasoning_effort: "medium",
            },
            checkpoint_id: "checkpoint-1",
          },
        },
      }),
    ).toEqual({
      metadata: { source: "test" },
      context: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
      config: {
        tags: ["manual"],
        configurable: {
          checkpoint_id: "checkpoint-1",
        },
      },
    });
  });

  it("promotes feature flags for runtime tool selection", () => {
    expect(
      promoteRuntimeContextSubmitOptions({
        config: {
          configurable: {
            context: {
              model: "openai:gpt-5.4-2026-03-05",
              feature_flags: ["web_search"],
            },
          },
        },
      }),
    ).toEqual({
      context: {
        model: "openai:gpt-5.4-2026-03-05",
        feature_flags: ["web_search"],
      },
    });
  });
});
