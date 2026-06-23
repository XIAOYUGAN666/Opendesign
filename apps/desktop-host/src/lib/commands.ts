import { invoke } from "@tauri-apps/api/core";
import type { PluginCatalogEntry } from "./pluginCatalog";
import type { ToolCallHistoryRecord, ToolRegistrySnapshot } from "./toolRegistry";
import type { ToolRuntimeStateSnapshot } from "./toolRuntimeState";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function startMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("start_mcp_server", { serverId });
}

export function listPlugins(): Promise<PluginCatalogEntry[]> {
  return invoke("list_plugins");
}

export function installPlugin(pluginId: string): Promise<ToolRegistrySnapshot> {
  return invoke("install_plugin", { pluginId });
}

export function listMcpServers(): Promise<ToolRegistrySnapshot> {
  return invoke("list_mcp_servers");
}

export function stopMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("stop_mcp_server", { serverId });
}

export function refreshMcpHealth(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("refresh_mcp_health", { serverId });
}

export function setToolEnabled(
  providerId: string,
  toolName: string,
  enabled: boolean,
): Promise<ToolRegistrySnapshot> {
  return invoke("set_tool_enabled", { providerId, toolName, enabled });
}

export function getToolRuntimeState(): Promise<ToolRuntimeStateSnapshot> {
  return invoke("get_tool_runtime_state");
}

export function setRuntimeToolEnabled(
  providerId: string,
  toolName: string,
  enabled: boolean,
): Promise<ToolRuntimeStateSnapshot> {
  return invoke("set_runtime_tool_enabled", { providerId, toolName, enabled });
}

export function listRecentToolCalls(
  limit = 100,
): Promise<ToolCallHistoryRecord[]> {
  return invoke("list_recent_tool_calls", { limit });
}

export function getToolRegistry(): Promise<ToolRegistrySnapshot> {
  return invoke("get_tool_registry");
}
