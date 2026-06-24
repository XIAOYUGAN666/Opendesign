import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  ProviderConnectionDialog,
  type ProviderConnectionRequest,
} from "../capabilities/ProviderConnectionDialog";
import type { PluginCatalogEntry } from "../lib/pluginCatalog";

const catalog = [
  {
    id: "provider-a",
    name: "Provider A",
    version: "1.0.0",
    description: "Managed local provider.",
    kind: "mcp",
    installState: "not_installed",
  },
] satisfies PluginCatalogEntry[];

describe("ProviderConnectionDialog", () => {
  it("submits a managed local provider connection", async () => {
    const user = userEvent.setup();
    const onConnect = vi.fn<(request: ProviderConnectionRequest) => void>();
    render(
      <ProviderConnectionDialog
        catalog={catalog}
        disabled={false}
        onConnect={onConnect}
      />,
    );

    await user.click(screen.getByRole("button", { name: "连接 Provider" }));
    await user.selectOptions(screen.getByLabelText("本地 Provider"), "provider-a");
    await user.click(screen.getByRole("button", { name: "连接" }));

    expect(onConnect).toHaveBeenCalledWith({
      mode: "managed-local",
      providerId: "provider-a",
    });
  });

  it("submits a remote MCP endpoint without auth", async () => {
    const user = userEvent.setup();
    const onConnect = vi.fn<(request: ProviderConnectionRequest) => void>();
    render(
      <ProviderConnectionDialog
        catalog={catalog}
        disabled={false}
        onConnect={onConnect}
      />,
    );

    await user.click(screen.getByRole("button", { name: "连接 Provider" }));
    await user.selectOptions(screen.getByLabelText("连接类型"), "remote-mcp");
    await user.type(screen.getByLabelText("名称"), "Docs MCP");
    await user.type(screen.getByLabelText("Endpoint"), "https://mcp.example.com/mcp");
    await user.click(screen.getByRole("button", { name: "连接" }));

    expect(onConnect).toHaveBeenCalledWith({
      mode: "remote-mcp",
      name: "Docs MCP",
      endpoint: "https://mcp.example.com/mcp",
      auth: { type: "none" },
    });
  });

  it("submits a remote MCP endpoint with a secret reference", async () => {
    const user = userEvent.setup();
    const onConnect = vi.fn<(request: ProviderConnectionRequest) => void>();
    render(
      <ProviderConnectionDialog
        catalog={catalog}
        disabled={false}
        onConnect={onConnect}
      />,
    );

    await user.click(screen.getByRole("button", { name: "连接 Provider" }));
    await user.selectOptions(screen.getByLabelText("连接类型"), "remote-mcp");
    await user.type(screen.getByLabelText("名称"), "Private MCP");
    await user.type(screen.getByLabelText("Endpoint"), "https://private.example.com/mcp");
    await user.selectOptions(screen.getByLabelText("认证"), "secret-ref");
    await user.type(screen.getByLabelText("Secret reference"), "secret-provider-token");
    await user.click(screen.getByRole("button", { name: "连接" }));

    expect(onConnect).toHaveBeenCalledWith({
      mode: "remote-mcp",
      name: "Private MCP",
      endpoint: "https://private.example.com/mcp",
      auth: { type: "secretRef", secretRef: "secret-provider-token" },
    });
  });
});
