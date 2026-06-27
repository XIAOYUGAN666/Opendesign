import { invoke } from "@tauri-apps/api/core";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  installMcpServer,
  listPlugins,
  listRecentToolCalls,
  refreshMcpHealth,
  startAgentServer,
  startMcpServer,
  stopMcpServer,
} from "../lib/commands";

vi.mock("@tauri-apps/api/core", () => ({
  invoke: vi.fn(),
}));

describe("commands", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("starts the agent server", async () => {
    vi.mocked(invoke).mockResolvedValueOnce(undefined);

    await startAgentServer();

    expect(invoke).toHaveBeenCalledWith("start_agent_server");
  });

  it("lists MCP plugins", async () => {
    const plugins = [{ id: "server-a" }];
    vi.mocked(invoke).mockResolvedValueOnce(plugins);

    await expect(listPlugins()).resolves.toBe(plugins);

    expect(invoke).toHaveBeenCalledWith("list_plugins");
  });

  it("uses MCP server lifecycle commands", async () => {
    vi.mocked(invoke).mockResolvedValue(undefined);

    await installMcpServer("server-a");
    await startMcpServer("server-a");
    await stopMcpServer("server-a");
    await refreshMcpHealth("server-a");

    expect(invoke).toHaveBeenNthCalledWith(1, "install_plugin", {
      pluginId: "server-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(2, "start_mcp_server", {
      serverId: "server-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(3, "stop_mcp_server", {
      serverId: "server-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(4, "refresh_mcp_health", {
      serverId: "server-a",
    });
  });

  it("lists recent tool calls", async () => {
    const calls = [{ id: "call-1" }];
    vi.mocked(invoke).mockResolvedValueOnce(calls);

    await expect(listRecentToolCalls(25)).resolves.toBe(calls);

    expect(invoke).toHaveBeenCalledWith("list_recent_tool_calls", { limit: 25 });
  });
});
