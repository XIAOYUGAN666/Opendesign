import { invoke } from "@tauri-apps/api/core";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  getCapabilityRegistry,
  getToolRuntimeState,
  installProvider,
  refreshProviderHealth,
  setRuntimeToolEnabled,
  startProvider,
  stopProvider,
} from "../lib/commands";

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

  it("gets capability registry through the Tauri command", async () => {
    const snapshot = { version: 1, capabilities: [] };
    vi.mocked(invoke).mockResolvedValueOnce(snapshot);

    await expect(getCapabilityRegistry()).resolves.toBe(snapshot);

    expect(invoke).toHaveBeenCalledWith("get_capability_registry");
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

  it("uses generic provider runtime commands", async () => {
    vi.mocked(invoke).mockResolvedValue(undefined);

    await installProvider("provider-a");
    await startProvider("provider-a");
    await stopProvider("provider-a");
    await refreshProviderHealth("provider-a");

    expect(invoke).toHaveBeenNthCalledWith(1, "install_provider", {
      providerId: "provider-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(2, "start_provider", {
      providerId: "provider-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(3, "stop_provider", {
      providerId: "provider-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(4, "refresh_provider_health", {
      providerId: "provider-a",
    });
  });
});
