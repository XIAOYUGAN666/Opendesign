import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({ PluginSkillsPanel: () => null }));
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
it("keeps Rhino activation in the connector without a credential settings flow", async () => {
  const retry = jest.fn().mockResolvedValue(browserPluginCatalog[1]);
  const getConfiguration = jest.fn();
  const verifyConnection = jest.fn();
  render(
    <PluginDetailPage
      plugin={{
        ...browserPluginCatalog[1],
        installationState: "activationPending",
        enabled: true,
      }}
      client={
        {
          retry,
          getConfiguration,
          verifyConnection,
        } as unknown as PluginHostClient
      }
      nativeRuntime
      onRefresh={jest.fn()}
      onClose={jest.fn()}
    />,
  );
  const connector = screen.getByRole("region", { name: /^连接器$/u });
  await userEvent.click(within(connector).getByRole("button", { name: "连接器操作" }));
  await waitFor(() =>
    expect(
      screen.getByRole("menuitem", { name: "重试激活" }),
    ).toBeVisible(),
  );
  expect(within(connector).getByText("等待激活")).toBeVisible();
  expect(
    within(connector).queryByRole("button", { name: /设置|保存|验证/u }),
  ).not.toBeInTheDocument();
  expect(getConfiguration).not.toHaveBeenCalled();
  await userEvent.click(
    screen.getByRole("menuitem", { name: "重试激活" }),
  );
  await waitFor(() => expect(retry).toHaveBeenCalledTimes(1));
  expect(verifyConnection).not.toHaveBeenCalled();
});
it.each(["update", "uninstall"] as const)(
  "submits %s for Rhino as a generic operation",
  async (method) => {
    const plugin = {
      ...browserPluginCatalog[1],
      installationState: "installed" as const,
    };
    const action = jest.fn().mockResolvedValue({ operationId: "operation" });
    const started = jest.fn();
    render(
      <PluginDetail
        plugin={plugin}
        client={{ [method]: action } as unknown as PluginHostClient}
        nativeRuntime
        onRefresh={jest.fn()}
        onOperationStarted={started}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    await userEvent.click(
      await screen.findByRole("menuitem", {
        name: method === "update" ? "更新" : "卸载",
      }),
    );
    if (method === "uninstall") {
      expect(action).not.toHaveBeenCalled();
      await userEvent.click(screen.getByRole("button", { name: "确认卸载" }));
    }
    await waitFor(() =>
      expect(action).toHaveBeenCalledWith({
        packageId: "rhino",
        expectedRevision: plugin.revision,
        requestId: expect.any(String),
      }),
    );
    expect(started).toHaveBeenCalledWith({ operationId: "operation" });
  },
);
it("keeps saved credentials distinct from verified engineering connection", () => {
  const plugin = {
    ...browserPluginCatalog[1],
    enabled: true,
    mcpReady: true,
    connectionSettings: { state: "storedUnverified" as const, secretSlots: [] },
  };
  render(
    <PluginDetail
      plugin={plugin}
      client={{} as PluginHostClient}
      nativeRuntime={false}
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByText("凭据已保存，待验证")).toBeVisible();
  expect(screen.queryByText("已连接", { exact: true })).not.toBeInTheDocument();
});

it("shows a connected Rhino without credential or recovery buttons", () => {
  const getConfiguration = jest.fn();
  render(
    <PluginDetailPage
      plugin={{
        ...browserPluginCatalog[1],
        installationState: "installed",
        enabled: true,
        engineeringReady: true,
        mcpReady: true,
        connectionSettings: { state: "connected", secretSlots: [] },
      }}
      client={{ getConfiguration } as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
      onClose={jest.fn()}
    />,
  );
  const connector = screen.getByRole("region", { name: /^连接器$/u });
  expect(within(connector).getByText("已连接")).toBeVisible();
  expect(within(connector).queryByRole("button")).not.toBeInTheDocument();
  expect(getConfiguration).not.toHaveBeenCalled();
});
