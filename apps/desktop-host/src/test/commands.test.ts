import { invoke } from "@tauri-apps/api/core";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { getToolRuntimeState, setRuntimeToolEnabled } from "../lib/commands";

vi.mock("@tauri-apps/api/core", () => ({
  invoke: vi.fn(),
}));

describe("commands", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("gets tool runtime state through the Tauri command", async () => {
    const snapshot = { version: 1, revision: 1, providers: [], tools: [] };
    vi.mocked(invoke).mockResolvedValueOnce(snapshot);

    await expect(getToolRuntimeState()).resolves.toBe(snapshot);

    expect(invoke).toHaveBeenCalledWith("get_tool_runtime_state");
  });

  it("sets runtime tool enabled through the Tauri command", async () => {
    const snapshot = { version: 1, revision: 2, providers: [], tools: [] };
    vi.mocked(invoke).mockResolvedValueOnce(snapshot);

    await expect(
      setRuntimeToolEnabled("opendesign-agent-native", "web_search", true),
    ).resolves.toBe(snapshot);

    expect(invoke).toHaveBeenCalledWith("set_runtime_tool_enabled", {
      providerId: "opendesign-agent-native",
      toolName: "web_search",
      enabled: true,
    });
  });
});
