import { describe, expect, test } from "vitest";

import { AppConfigError, readAppConfig } from "@/config/env";

describe("readAppConfig", () => {
  test("accepts a local Agent Server URL and agent id", () => {
    expect(
      readAppConfig({
        VITE_LANGGRAPH_API_URL: "http://127.0.0.1:2024/",
        VITE_LANGGRAPH_ASSISTANT_ID: "agent",
      }),
    ).toEqual({
      langGraphApiUrl: "http://127.0.0.1:2024",
      langGraphAssistantId: "agent",
    });
  });

  test("rejects a missing Agent Server URL", () => {
    expect(() =>
      readAppConfig({ VITE_LANGGRAPH_ASSISTANT_ID: "agent" }),
    ).toThrow(AppConfigError);
  });

  test("rejects a non-http Agent Server URL", () => {
    expect(() =>
      readAppConfig({
        VITE_LANGGRAPH_API_URL: "file:///C:/agent-server",
        VITE_LANGGRAPH_ASSISTANT_ID: "agent",
      }),
    ).toThrow("http or https");
  });
});
