import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginViewV3 } from "@/lib/plugins/generated/host-contract.v3";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));

const plugin: PluginViewV3 = {
  ...browserPluginCatalog[1],
  schemaVersion: 3,
  enabled: false,
  installationState: "installed",
  softwareConnection: {
    state: "disconnected",
    reason: "nativeComponentUnavailable",
    retryDisposition: "userAction",
  },
};

it("uses the same explicit connector action for Rhino while the package is disabled", async () => {
  const user = userEvent.setup();
  const connect = jest.fn().mockResolvedValue(plugin);
  const install = jest.fn();
  render(
    <PluginDetailPage
      onClose={jest.fn()}
      plugin={plugin}
      client={
        {
          connect,
          install,
          get: jest.fn().mockResolvedValue(plugin),
        } as unknown as PluginHostClient
      }
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await user.click(screen.getByRole("button", { name: "插件操作" }));
  await user.click(await screen.findByRole("menuitem", { name: "重新连接" }));
  await waitFor(() => expect(connect).toHaveBeenCalledTimes(1));
  expect(connect).toHaveBeenCalledWith(
    expect.objectContaining({ packageId: "rhino" }),
  );
  expect(install).not.toHaveBeenCalled();
});

it("offers the same reconnection control after a confirmed native software connection", async () => {
  render(
    <PluginDetailPage
      onClose={jest.fn()}
      plugin={{
        ...plugin,
        softwareConnection: {
          state: "connected",
          reason: "none",
          retryDisposition: "automatic",
        },
      }}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(
    await screen.findByRole("menuitem", { name: "重新连接" }),
  ).not.toHaveAttribute("aria-disabled", "true");
  expect(screen.getByText("已停用")).toBeInTheDocument();
});
