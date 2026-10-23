import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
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
    await userEvent.click(
      screen.getByRole("button", {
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
  expect(screen.getByText("已保存，尚未验证")).toBeVisible();
  expect(screen.queryByText("已连接", { exact: true })).not.toBeInTheDocument();
});
