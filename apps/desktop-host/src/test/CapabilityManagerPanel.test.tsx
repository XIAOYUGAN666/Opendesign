import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CapabilityManagerPanel } from "../capabilities/CapabilityManagerPanel";
import type { CapabilityItem } from "../lib/capabilityManager";

const capabilities = [
  {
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
  },
  {
    toolName: "dlubal_rfem_get_active_model_info",
    displayName: "读取当前模型",
    providerId: "dlubal-rfem-mcp_server",
    providerName: "Dlubal RFEM",
    providerStatus: "stopped",
    domain: "engineering_software",
    action: "read",
    risk: "read",
    enabled: true,
    execution: "mcp",
    approvalRequired: false,
    unavailableReason: "provider_stopped",
  },
] satisfies CapabilityItem[];

describe("CapabilityManagerPanel", () => {
  it("renders domain, provider status, risk, and unavailable reason", () => {
    render(
      <CapabilityManagerPanel
        capabilities={capabilities}
        isMutating={false}
        onToggle={vi.fn()}
      />,
    );

    expect(screen.getByText("web")).toBeInTheDocument();
    expect(screen.getByText("engineering_software")).toBeInTheDocument();
    expect(screen.getByText("provider_stopped")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "禁用 网页搜索" })).toBeInTheDocument();
  });

  it("toggles a capability through the provided callback", async () => {
    const user = userEvent.setup();
    const onToggle = vi.fn();
    render(
      <CapabilityManagerPanel
        capabilities={capabilities}
        isMutating={false}
        onToggle={onToggle}
      />,
    );

    await user.click(screen.getByRole("button", { name: "禁用 网页搜索" }));

    expect(onToggle).toHaveBeenCalledWith(
      "opendesign-agent-native",
      "web_search",
      false,
    );
  });
});
