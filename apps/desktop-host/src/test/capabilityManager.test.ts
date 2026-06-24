import { describe, expect, it } from "vitest";
import { buildCapabilityItems } from "../lib/capabilityManager";
import type { CapabilityRegistrySnapshot } from "../lib/capabilityRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";

const capabilityRegistry = {
  version: 1,
  capabilities: [
    {
      capabilityId: "web_search",
      providerId: "opendesign-system",
      domain: "web",
      resourceType: "external_web",
      actions: ["read"],
      risks: ["read"],
      execution: "server",
      displayName: "OpenDesign System",
      description: "Current web lookup capability.",
      profiles: {},
    },
    {
      capabilityId: "rfem_software",
      providerId: "dlubal-rfem-mcp_server",
      domain: "engineering_software",
      resourceType: "desktop_software",
      actions: ["read", "update"],
      risks: ["read", "write"],
      execution: "mcp",
      displayName: "Dlubal RFEM",
      description: "RFEM software capability.",
      profiles: { interrupt: { required: true } },
    },
  ],
} satisfies CapabilityRegistrySnapshot;

const runtime = {
  version: 1,
  revision: 2,
  providers: [
    { providerId: "opendesign-system", status: "running" },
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
      providerId: "opendesign-system",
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
  it("builds capability items from capability registry metadata and runtime state", () => {
    const items = buildCapabilityItems(capabilityRegistry, runtime);

    expect(items).toHaveLength(2);
    expect(items[0]).toMatchObject({
      toolName: "web_search",
      displayName: "web_search",
      providerId: "opendesign-system",
      providerName: "OpenDesign System",
      providerStatus: "running",
      domain: "web",
      action: "read",
      risk: "read",
      enabled: true,
      execution: "server",
      approvalRequired: false,
      unavailableReason: "available",
    });
    expect(items[1]).toMatchObject({
      toolName: "dlubal_rfem_get_active_model_info",
      providerId: "dlubal-rfem-mcp_server",
      providerName: "Dlubal RFEM",
      providerStatus: "stopped",
      domain: "engineering_software",
      action: "read, update",
      risk: "read, write",
      enabled: true,
      execution: "mcp",
      approvalRequired: true,
      unavailableReason: "provider_stopped",
    });
  });

  it("does not infer tool rows from metadata without runtime state", () => {
    const items = buildCapabilityItems(capabilityRegistry, null);

    expect(items).toEqual([]);
  });
});
