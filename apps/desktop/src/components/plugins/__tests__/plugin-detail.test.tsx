import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginViewV2 } from "@/lib/plugins/generated/host-contract.v3";
const plugin: PluginViewV2 = {
  schemaVersion: 2,
  packageId: "third-package",
  displayName: "Third package",
  description: "Engineering tools",
  enabled: false,
  engineeringReady: false,
  mcpReady: false,
  installationState: "notInstalled",
  revision: 3,
  presentation: {
    name: "Third package",
    category: "engineering",
    iconKey: "generic",
  },
  connectionSettings: { state: "unverified", secretSlots: [] },
};
it("installs a generic package with its authoritative revision", async () => {
  const install = jest.fn().mockResolvedValue({ operationId: "op" });
  const registered = jest.fn();
  render(
    <PluginDetail
      plugin={plugin}
      client={{ install } as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
      onOperationStarted={registered}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  await waitFor(() =>
    expect(install).toHaveBeenCalledWith({
      packageId: "third-package",
      expectedRevision: 3,
      requestId: expect.any(String),
    }),
  );
  expect(registered).toHaveBeenCalledWith({ operationId: "op" });
});
it("submits the overall enabled intent and reads status back", async () => {
  const setEnabled = jest.fn().mockResolvedValue(plugin);
  const refresh = jest.fn();
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed" }}
      client={{ setEnabled } as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={refresh}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "启用" }));
  await waitFor(() =>
    expect(setEnabled).toHaveBeenCalledWith(
      expect.objectContaining({
        packageId: "third-package",
        expectedRevision: 3,
        enabled: true,
      }),
    ),
  );
  expect(refresh).toHaveBeenCalledTimes(1);
});
it("does not offer native mutations in browser mode", () => {
  render(
    <PluginDetail
      plugin={plugin}
      client={{} as PluginHostClient}
      nativeRuntime={false}
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByRole("button", { name: "安装" })).toBeDisabled();
  expect(screen.getByText("尚未验证")).toBeVisible();
});
it("does not carry pending mutation into a replacement package or clear its newer action", async () => {
  let resolveOld!: () => void;
  let resolveNew!: () => void;
  const setEnabled = jest
    .fn()
    .mockImplementationOnce(
      () =>
        new Promise<void>((resolve) => {
          resolveOld = resolve;
        }),
    )
    .mockImplementationOnce(
      () =>
        new Promise<void>((resolve) => {
          resolveNew = resolve;
        }),
    );
  const client = { setEnabled } as unknown as PluginHostClient;
  const refresh = jest.fn();
  const props = { client, nativeRuntime: true, onRefresh: refresh };
  const { rerender } = render(
    <PluginDetail
      {...props}
      plugin={{ ...plugin, installationState: "installed" }}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "启用" }));
  rerender(
    <PluginDetail
      {...props}
      plugin={{
        ...plugin,
        packageId: "next-package",
        revision: 4,
        installationState: "installed",
      }}
    />,
  );
  expect(screen.getByRole("button", { name: "启用" })).toBeEnabled();
  await userEvent.click(screen.getByRole("button", { name: "启用" }));
  await act(async () => resolveOld());
  expect(screen.getByRole("button", { name: "启用" })).toBeDisabled();
  await act(async () => resolveNew());
  expect(screen.getByRole("button", { name: "启用" })).toBeEnabled();
});
it("closes an old package uninstall confirmation before a replacement can be submitted", async () => {
  const uninstall = jest.fn();
  const props = {
    client: { uninstall } as unknown as PluginHostClient,
    nativeRuntime: true,
    onRefresh: jest.fn(),
  };
  const { rerender } = render(
    <PluginDetail
      {...props}
      plugin={{ ...plugin, installationState: "installed" }}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "卸载" }));
  expect(screen.getByRole("alertdialog")).toBeVisible();
  rerender(
    <PluginDetail
      {...props}
      plugin={{
        ...plugin,
        packageId: "replacement",
        displayName: "Replacement",
        revision: 4,
        installationState: "installed",
      }}
    />,
  );
  expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  expect(uninstall).not.toHaveBeenCalled();
});
