import { invoke } from "@tauri-apps/api/core";
import type {
  McpVisibleToolsSnapshot,
  PluginCatalogEntry,
} from "./pluginCatalog";
import type { ToolCallHistoryRecord } from "./toolHistory";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function listPlugins(): Promise<PluginCatalogEntry[]> {
  return invoke("list_plugins");
}

export function installMcpServer(serverId: string): Promise<void> {
  return invoke("install_plugin", { pluginId: serverId });
}

export function startMcpServer(serverId: string): Promise<void> {
  return invoke("start_mcp_server", { serverId });
}

export function stopMcpServer(serverId: string): Promise<void> {
  return invoke("stop_mcp_server", { serverId });
}

export function refreshMcpHealth(serverId: string): Promise<void> {
  return invoke("refresh_mcp_health", { serverId });
}

export function listMcpTools(serverId: string): Promise<McpVisibleToolsSnapshot> {
  return invoke("list_mcp_tools", { serverId });
}

export function setMcpToolVisibility(
  serverId: string,
  toolName: string,
  enabled: boolean,
): Promise<McpVisibleToolsSnapshot> {
  return invoke("set_mcp_tool_visibility", { serverId, toolName, enabled });
}

export function listRecentToolCalls(
  limit = 100,
): Promise<ToolCallHistoryRecord[]> {
  return invoke("list_recent_tool_calls", { limit });
}
