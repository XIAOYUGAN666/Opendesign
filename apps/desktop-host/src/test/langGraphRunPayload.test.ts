import { describe, expect, it } from "vitest";
import { buildLangGraphRunPayload } from "../assistant/langGraphStream";
import { modelRunConfig } from "../assistant/modelCatalog";

describe("LangGraph stream payload", () => {
  it("passes selected model through top-level runtime context", () => {
    const signal = new AbortController().signal;

    const payload = buildLangGraphRunPayload(
      [{ type: "human", content: "hello" }],
      {
        abortSignal: signal,
        runConfig: modelRunConfig("openai:gpt-5.4-mini-2026-03-17"),
      },
    );

    expect(payload.input).toEqual({
      messages: [{ type: "human", content: "hello" }],
    });
    expect(payload.context).toEqual({
      modelName: "openai:gpt-5.4-mini-2026-03-17",
      approvalModeSnapshot: "request_approval",
    });
    expect(payload.config).toBeUndefined();
    expect(payload.signal).toBe(signal);
    expect(payload.onDisconnect).toBe("cancel");
    expect(payload.streamMode).toEqual(["messages", "updates", "custom"]);
  });

  it("keeps LangGraph command and checkpoint metadata", () => {
    const payload = buildLangGraphRunPayload([], {
      abortSignal: new AbortController().signal,
      checkpointId: "checkpoint-1",
      command: { resume: "approve" },
    });

    expect(payload.input).toBeNull();
    expect(payload.command).toEqual({ resume: "approve" });
    expect(payload.checkpoint).toEqual({
      checkpoint_id: "checkpoint-1",
      checkpoint_map: null,
      checkpoint_ns: "",
    });
  });
});
