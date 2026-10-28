import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
it("reconnects a waiting Rhino without retrying installation or asking for credentials", async () => {
  const reconnect = jest.fn().mockResolvedValue(browserPluginCatalog[1]);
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
          reconnect,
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
  expect(within(connector).getByText("等待连接")).toBeVisible();
  expect(
    within(connector).queryByRole("button", { name: /设置|保存|验证/u }),
  ).not.toBeInTheDocument();
  expect(getConfiguration).not.toHaveBeenCalled();
  await userEvent.click(
    within(connector).getByRole("button", { name: "重新连接" }),
  );
  await waitFor(() => expect(reconnect).toHaveBeenCalledTimes(1));
  expect(await screen.findByText(/未能连接到 Rhino 桥接插件/u)).toBeVisible();
  expect(screen.queryByText(/连接请求已发送/u)).not.toBeInTheDocument();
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

it("keeps reconnect available for a connected Rhino without credential settings", () => {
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
  expect(
    within(connector).getByRole("button", { name: "重新连接" }),
  ).toBeEnabled();
  expect(getConfiguration).not.toHaveBeenCalled();
});

it("shows a reconnect error even if the same plugin revision changes while waiting", async () => {
  let reject!: (error: unknown) => void;
  const reconnect = jest.fn(() => new Promise((_resolve, fail) => { reject = fail; }));
  const plugin = { ...browserPluginCatalog[1], enabled: true, installationState: "activationPending" as const };
  const client = { reconnect } as unknown as PluginHostClient;
  const renderDetail = (revision: number) => <PluginDetail plugin={{ ...plugin, revision }} client={client} nativeRuntime onRefresh={jest.fn()} />;
  const view = render(renderDetail(plugin.revision));
  await userEvent.click(screen.getByRole("button", { name: "重新连接" }));
  view.rerender(renderDetail(plugin.revision + 1));
  reject({ category: "revisionConflict" });
  expect(await screen.findByText(/插件状态已变化，请刷新后重试/u)).toBeVisible();
});

it("clears a reconnect conflict after Rhino becomes connected", async () => {
  const reconnect = jest.fn().mockRejectedValue({ category: "revisionConflict" });
  const plugin = { ...browserPluginCatalog[1], enabled: true, engineeringReady: false, installationState: "activationPending" as const };
  const client = { reconnect } as unknown as PluginHostClient;
  const view = render(<PluginDetail plugin={plugin} client={client} nativeRuntime onRefresh={jest.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "重新连接" }));
  expect(await screen.findByText(/插件状态已变化，请刷新后重试/u)).toBeVisible();
  view.rerender(<PluginDetail plugin={{ ...plugin, engineeringReady: true, connectionSettings: { ...plugin.connectionSettings, state: "connected" } }} client={client} nativeRuntime onRefresh={jest.fn()} />);
  await waitFor(() => expect(screen.queryByText(/插件状态已变化，请刷新后重试/u)).not.toBeInTheDocument());
});
