import { invoke } from "@tauri-apps/api/core";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  installMcpServer,
  clearMcpServerLogs,
  getMcpServerLogs,
  listMcpTools,
  listPlugins,
  refreshMcpHealth,
  setMcpToolVisibility,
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

  it("uses MCP server log commands", async () => {
    const logs = [
      {
        serverId: "server-a",
        timestamp: "2026-07-06T00:00:00Z",
        sequence: 1,
        stream: "stdout",
        message: "ready",
      },
    ];
    vi.mocked(invoke).mockResolvedValueOnce(logs).mockResolvedValueOnce(undefined);

    await expect(getMcpServerLogs("server-a")).resolves.toBe(logs);
    await expect(clearMcpServerLogs("server-a")).resolves.toBeUndefined();

    expect(invoke).toHaveBeenNthCalledWith(1, "get_mcp_server_logs", {
      serverId: "server-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(2, "clear_mcp_server_logs", {
      serverId: "server-a",
    });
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
    const installed = {
      serverId: "server-a",
      status: "stopped",
      url: null,
      error: null,
    };
    const running = {
      serverId: "server-a",
      status: "running",
      url: "http://127.0.0.1:8765/mcp",
      error: null,
    };
    const stopped = {
      serverId: "server-a",
      status: "stopped",
      url: null,
      error: null,
    };
    const error = {
      serverId: "server-a",
      status: "error",
      url: null,
      error: "MCP server did not become ready",
    };
    vi.mocked(invoke)
      .mockResolvedValueOnce(installed)
      .mockResolvedValueOnce(running)
      .mockResolvedValueOnce(stopped)
      .mockResolvedValueOnce(error);

    await expect(installMcpServer("server-a")).resolves.toBe(installed);
    await expect(startMcpServer("server-a")).resolves.toBe(running);
    await expect(stopMcpServer("server-a")).resolves.toBe(stopped);
    await expect(refreshMcpHealth("server-a")).resolves.toBe(error);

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

  it("uses MCP tool visibility commands", async () => {
    const snapshot = { serverId: "server-a", tools: [] };
    vi.mocked(invoke).mockResolvedValue(snapshot);

    await expect(listMcpTools("server-a")).resolves.toBe(snapshot);
    await expect(
      setMcpToolVisibility("server-a", "dlubal_rfem_run_rfem_script", false),
    ).resolves.toBe(snapshot);

    expect(invoke).toHaveBeenNthCalledWith(1, "list_mcp_tools", {
      serverId: "server-a",
    });
    expect(invoke).toHaveBeenNthCalledWith(2, "set_mcp_tool_visibility", {
      serverId: "server-a",
      toolName: "dlubal_rfem_run_rfem_script",
      enabled: false,
    });
  });
});
