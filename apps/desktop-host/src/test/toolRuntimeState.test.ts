import { describe, expect, it } from "vitest";
import {
  findRuntimeProvider,
  summarizeToolRuntimeState,
  toolsForRuntimeProvider,
  unavailableReason,
  type ToolRuntimeStateSnapshot,
} from "../lib/toolRuntimeState";

const snapshot = {
  version: 1,
  revision: 3,
  providers: [
    {
      providerId: "opendesign-system",
      status: "running",
      sessionMode: "stateless",
    },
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
      action: "search",
      risks: ["external_effect"],
      enabled: true,
      execution: "server",
      ui: { placement: "toolbar" },
    },
    {
      toolName: "dlubal_rfem_get_active_model_info",
      capabilityId: "rfem_software",
      providerId: "dlubal-rfem-mcp_server",
      action: "read",
      risks: ["read"],
      enabled: true,
      execution: "mcp",
      ui: { placement: "panel" },
    },
  ],
} satisfies ToolRuntimeStateSnapshot;

describe("toolRuntimeState", () => {
  it("summarizes enabled tools and running providers", () => {
    expect(summarizeToolRuntimeState(snapshot)).toEqual({
      revision: 3,
      runningProviders: 1,
      enabledTools: 2,
    });
  });

  it("finds providers and provider tools", () => {
    expect(findRuntimeProvider(snapshot, "opendesign-system")?.status).toBe(
      "running",
    );
    expect(toolsForRuntimeProvider(snapshot, "dlubal-rfem-mcp_server")).toHaveLength(
      1,
    );
  });

  it("explains unavailable tools from runtime state", () => {
    expect(unavailableReason(snapshot, snapshot.tools[1])).toBe("provider_stopped");
  });
});
