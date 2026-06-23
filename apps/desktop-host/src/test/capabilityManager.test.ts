import { describe, expect, it } from "vitest";
import { buildCapabilityItems } from "../lib/capabilityManager";
import type { ToolRegistrySnapshot } from "../lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";

const registry = {
  revision: 1,
  updatedAt: "2026-06-23T00:00:00Z",
  providers: [
    {
      id: "opendesign-agent-native",
      name: "OpenDesign 内置工具",
      kind: "native",
      status: "running",
    },
    {
      id: "dlubal-rfem-mcp_server",
      name: "Dlubal RFEM",
      kind: "mcp",
      status: "running",
      error: "stale registry error",
    },
  ],
  tools: [
    {
      name: "web_search",
      displayName: "网页搜索",
      provider: "opendesign-agent-native",
      kind: "native",
      category: "search",
      risk: "external_effect",
      enabled: false,
      interrupt: { required: false, allowedDecisions: [], description: "" },
      domain: "web",
      capability: "search",
      execution: "server",
    },
    {
      name: "dlubal_rfem_get_active_model_info",
      displayName: "读取当前模型",
      provider: "dlubal-rfem-mcp_server",
      kind: "mcp",
      category: "read",
      risk: "read",
      enabled: true,
      interrupt: { required: true, allowedDecisions: ["approve"], description: "" },
      domain: "rfem",
      capability: "read",
      execution: "mcp",
    },
  ],
} satisfies ToolRegistrySnapshot;

const runtime = {
  version: 1,
  revision: 2,
  providers: [
    { providerId: "opendesign-agent-native", status: "running" },
    {
      providerId: "dlubal-rfem-mcp_server",
      status: "stopped",
      message: "RFEM is not running",
    },
  ],
  tools: [
    {
      toolName: "web_search",
      capabilityId: "web_search",
      providerId: "opendesign-agent-native",
      enabled: true,
      execution: "server",
      ui: { placement: "toolbar" },
    },
    {
      toolName: "dlubal_rfem_get_active_model_info",
      capabilityId: "rfem_software",
      providerId: "dlubal-rfem-mcp_server",
      enabled: true,
      execution: "mcp",
      ui: { placement: "panel" },
    },
  ],
} satisfies ToolRuntimeStateSnapshot;

describe("capabilityManager", () => {
  it("builds capability items from registry metadata and runtime state", () => {
    const items = buildCapabilityItems(registry, runtime);

    expect(items).toHaveLength(2);
    expect(items[0]).toMatchObject({
      toolName: "web_search",
      displayName: "网页搜索",
      providerId: "opendesign-agent-native",
      providerName: "OpenDesign 内置工具",
      providerStatus: "running",
      domain: "web",
      action: "search",
      risk: "external_effect",
      enabled: true,
      execution: "server",
      approvalRequired: false,
      unavailableReason: "available",
    });
    expect(items[1]).toMatchObject({
      toolName: "dlubal_rfem_get_active_model_info",
      providerId: "dlubal-rfem-mcp_server",
      providerStatus: "stopped",
      domain: "engineering_software",
      action: "read",
      risk: "read",
      enabled: true,
      execution: "mcp",
      approvalRequired: true,
      unavailableReason: "provider_stopped",
    });
  });

  it("falls back to registry state while runtime state is loading", () => {
    const items = buildCapabilityItems(registry, null);

    expect(items.map((item) => [item.toolName, item.enabled])).toEqual([
      ["web_search", false],
      ["dlubal_rfem_get_active_model_info", true],
    ]);
  });
});
