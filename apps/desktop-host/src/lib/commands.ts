import { invoke } from "@tauri-apps/api/core";
import type { ToolRegistrySnapshot } from "./toolRegistry";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function startMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("start_mcp_server", { serverId });
}

export function stopMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("stop_mcp_server", { serverId });
}

export function getToolRegistry(): Promise<ToolRegistrySnapshot> {
  return invoke("get_tool_registry");
}

export function resumeInterrupt(decision: unknown): Promise<void> {
  return invoke("resume_interrupt", { decision });
}
