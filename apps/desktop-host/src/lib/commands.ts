import { invoke } from "@tauri-apps/api/core";
import type {
  McpServerLogEntry,
  McpServerSnapshot,
  McpServerUninstallResult,
  McpVisibleToolsSnapshot,
  PluginCatalogEntry,
} from "./pluginCatalog";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function listPlugins(): Promise<PluginCatalogEntry[]> {
  return invoke("list_plugins");
}

export function installMcpServer(serverId: string): Promise<McpServerSnapshot> {
  return invoke("install_plugin", { pluginId: serverId });
}

export function uninstallMcpServer(
  serverId: string,
): Promise<McpServerUninstallResult> {
  return invoke("uninstall_plugin", { serverId });
}

export function startMcpServer(serverId: string): Promise<McpServerSnapshot> {
  return invoke("start_mcp_server", { serverId });
}

export function stopMcpServer(serverId: string): Promise<McpServerSnapshot> {
  return invoke("stop_mcp_server", { serverId });
}

export function refreshMcpHealth(serverId: string): Promise<McpServerSnapshot> {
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

export function getMcpServerLogs(serverId: string): Promise<McpServerLogEntry[]> {
  return invoke("get_mcp_server_logs", { serverId });
}

export function clearMcpServerLogs(serverId: string): Promise<void> {
  return invoke("clear_mcp_server_logs", { serverId });
}
